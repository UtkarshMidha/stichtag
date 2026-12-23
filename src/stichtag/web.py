"""The web app: search on a date, watch the reranker work, compare versions."""

import json
import re
import threading
import time
from collections.abc import Iterator
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .fetch import ACTS
from .english import English, same_place
from .rank import Ranker
from .search import connect, history, search

STATIC = Path(__file__).parent / "static"


class Query(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    on: date
    act: str | None = None


def changes(old: str, new: str) -> list[tuple[str, str]]:
    """Word by word: '=' unchanged, '-' removed, '+' added."""
    a, b = re.findall(r"\S+\s*", old), re.findall(r"\S+\s*", new)
    out = []
    for kind, i, j, k, m in SequenceMatcher(None, [w.strip() for w in a], [w.strip() for w in b], autojunk=False).get_opcodes():
        if kind == "equal":
            out.append(("=", "".join(b[k:m])))
        else:
            out += [(sign, "".join(words)) for sign, words in (("-", a[i:j]), ("+", b[k:m])) if words]
    return out


def create_app(db: Path, models: Path, db_en: Path) -> FastAPI:
    app = FastAPI(title="Stichtag")
    english = English(db_en)
    ranker = Ranker(connect(db), models)
    busy = threading.Lock()  # one model call at a time, or parallel searches would fight for the processor

    @app.get("/", include_in_schema=False)
    def page():
        return FileResponse(STATIC / "index.html")

    @app.middleware("http")
    async def fresh(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-cache")  # always ask, so an update shows at once
        return response

    @app.get("/api/laws")
    def laws() -> dict[str, list[tuple[str, int]]]:
        """Per law: each version's date and how many paragraphs are new or changed in it."""
        con = connect(db)
        try:
            return {act: [tuple(r) for r in con.execute("SELECT valid_from, count(*) FROM provision WHERE act = ? GROUP BY 1 ORDER BY 1", (act,))] for act in ACTS.values()}
        finally:
            con.close()

    @app.get("/api/history")
    def versions(act: str, article: str, paragraph: str = "") -> list[dict]:
        con = connect(db)
        try:
            rows = history(con, act, article, paragraph)
        finally:
            con.close()
        def parts(old: str | None, new: str) -> list[tuple[str, str]]:
            return changes(old, new) if old else [("=", new)]

        out, before = [], (None, None)
        for r in rows:
            title, text = english.of(r)
            out.append({**{k: r[k] for k in ("id", "valid_from", "valid_to", "source")}, "title": {"de": r["title"], "en": title},
                        "parts": {"de": parts(before[0], r["text"]), "en": parts(before[1], text) if text else None}})
            before = r["text"], text
        return out

    @app.post("/api/search")
    def ask(query: Query) -> StreamingResponse:
        """One JSON object per line: the candidates at once, then each rating, then the final order."""
        def lines() -> Iterator[dict]:
            began = time.perf_counter()
            with busy:
                found = ranker.find(query.question, query.on, query.act)
            con = connect(db)
            try:
                words = {r["id"]: n for n, r in enumerate(search(con, query.question, query.on, query.act, 50), 1)}
            finally:
                con.close()
            results = []
            for i in found:
                row = ranker.rows[int(ranker.owner[i])]
                title, text = english.of(row)
                piece = ranker.texts[i].split("\n", 1)[1]
                results.append({**{k: row[k] for k in ("id", "act", "article", "paragraph", "valid_from", "valid_to")},
                                "title": {"de": row["title"], "en": title}, "keyword_place": words.get(row["id"]),
                                "snippet": {"de": piece[:400], "en": same_place(piece, row["text"], text)}})
            yield {"stage": "found", "ms": round(1000 * (time.perf_counter() - began)), "results": results}
            rated, rating = [], ranker.rate(query.question, found)
            while True:
                with busy:
                    one = next(rating, None)
                if one is None:
                    break
                rated.append((one[1], int(ranker.owner[one[0]])))
                yield {"stage": "rated", "done": len(rated), "of": len(found), "id": rated[-1][1]}
            yield {"stage": "done", "ms": round(1000 * (time.perf_counter() - began)), "order": [i for _, i in sorted(rated, reverse=True)]}

        return StreamingResponse((json.dumps(x, ensure_ascii=False) + "\n" for x in lines()), media_type="application/x-ndjson")

    app.mount("/static", StaticFiles(directory=STATIC))
    return app
