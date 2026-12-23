"""Search the paragraphs that were in the consolidated text on a given date."""

import re
import sqlite3
from datetime import date
from pathlib import Path


def connect(db: Path) -> sqlite3.Connection:
    if not db.exists():
        raise SystemExit(f"{db} is missing. Run: stichtag fetch, then stichtag build")
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    return con


def search(con: sqlite3.Connection, query: str, on: date, act: str | None = None, k: int = 5) -> list[sqlite3.Row]:
    # Exact words only. rank.py searches by meaning.
    words = re.findall(r"\w+", query)
    if not words:
        return []
    return con.execute(
        """SELECT p.*, -bm25(provision_fts, 2.0, 1.0) AS score
           FROM provision_fts JOIN provision p ON p.id = provision_fts.rowid
           WHERE provision_fts MATCH :q AND p.valid_from <= :on
             AND (p.valid_to IS NULL OR p.valid_to > :on) AND (:act IS NULL OR p.act = :act)
           ORDER BY bm25(provision_fts, 2.0, 1.0) LIMIT :k""",
        {"q": " OR ".join(f'"{w}"' for w in words), "on": on.isoformat(), "act": act, "k": k},
    ).fetchall()


def history(con: sqlite3.Connection, act: str, article: str, paragraph: str = "") -> list[sqlite3.Row]:
    return con.execute(
        "SELECT * FROM provision WHERE act = ? AND article = ? AND paragraph = ? ORDER BY valid_from",
        (act, article, paragraph),
    ).fetchall()
