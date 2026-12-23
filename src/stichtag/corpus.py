"""Merge dated versions into one timeline per paragraph and store it in SQLite."""

import re
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .fetch import ACTS
from .parse import Provision, parse

SCHEMA = """
CREATE TABLE provision (
  id INTEGER PRIMARY KEY, act TEXT, article TEXT, paragraph TEXT, title TEXT, text TEXT,
  valid_from TEXT, valid_to TEXT, source TEXT);
CREATE INDEX provision_key ON provision (act, article, paragraph);
CREATE VIRTUAL TABLE provision_fts USING fts5(title, text, content=provision, content_rowid=id);
"""


def same(a: str, b: str) -> bool:
    """Ignore spacing and punctuation, which differ between EUR-Lex exports."""
    return re.sub(r"\W+", "", a) == re.sub(r"\W+", "", b)


def timeline(versions: list[tuple[str, str, list[Provision] | None]]) -> list[dict]:
    """versions: (date, celex, provisions) in date order; None means the text is unavailable.

    valid_to is exclusive. An unavailable version ends everything before it, so a search in
    that gap finds nothing instead of returning text that may be outdated.
    """
    rows, current = [], {}
    for date, celex, provisions in versions:
        new = {(p.article, p.paragraph): p for p in provisions or []}
        for key in list(current):
            if key not in new or not same(current[key]["text"], new[key].text):
                current.pop(key)["valid_to"] = date
        for key, p in new.items():
            if key not in current:
                current[key] = {**vars(p), "valid_from": date, "valid_to": None, "source": celex}
                rows.append(current[key])
    return rows


def _parse_file(path: Path) -> list[Provision] | None:
    return (parse(path.read_bytes()) or None) if path.exists() else None


def build(raw: Path, db: Path) -> tuple[int, list[str]]:
    """Return the number of rows and the versions without usable text."""
    celexes = sorted((raw / "versions.txt").read_text(encoding="utf-8").split())
    with ProcessPoolExecutor(4) as pool:
        parsed = dict(zip(celexes, pool.map(_parse_file, [raw / f"{c}.html" for c in celexes])))
    fresh = db.with_suffix(".tmp")
    fresh.unlink(missing_ok=True)
    con = sqlite3.connect(fresh)
    con.executescript(SCHEMA)
    for code, act in ACTS.items():
        versions = [(f"{c[-8:-4]}-{c[-4:-2]}-{c[-2:]}", c, parsed[c]) for c in celexes if c[1:10] == code]
        con.executemany(
            "INSERT INTO provision (act, article, paragraph, title, text, valid_from, valid_to, source)"
            " VALUES (:act, :article, :paragraph, :title, :text, :valid_from, :valid_to, :source)",
            [{"act": act, **row} for row in timeline(versions)],
        )
    con.execute("INSERT INTO provision_fts(provision_fts) VALUES ('rebuild')")
    con.commit()
    count = con.execute("SELECT count(*) FROM provision").fetchone()[0]
    con.close()
    fresh.replace(db)
    return count, [c for c in celexes if parsed[c] is None]
