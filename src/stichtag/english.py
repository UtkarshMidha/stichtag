"""The English wording of a German paragraph version, for display. The search itself uses the German texts."""

import re
import sqlite3
from collections import defaultdict
from pathlib import Path

from .search import connect


def same_place(piece: str, german: str, english: str) -> str:
    """The English passage at about the same position as a piece of the German text."""
    start = int(len(english) * max(german.find(piece), 0) / max(len(german), 1))
    if start:
        cut = re.search(r"[.;:] ", english[max(start - 80, 0):])
        start = max(start - 80, 0) + cut.end() if cut else start
    return english[start:start + 400]


class English:
    def __init__(self, db: Path):
        self.rows: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
        con = connect(db)
        for r in con.execute("SELECT * FROM provision ORDER BY id"):
            self.rows[r["act"], r["article"]].append(r)
        con.close()

    def of(self, row: sqlite3.Row) -> tuple[str, str]:
        """Title and text, or two empty strings when EUR-Lex has no matching English paragraph."""
        day = row["valid_from"]
        article = [r for r in self.rows[row["act"], row["article"]] if r["valid_from"] <= day < (r["valid_to"] or "9999")]
        found = [r for r in article if r["paragraph"] == row["paragraph"]]
        # Older lists of definitions look like numbered paragraphs in English only, so take the whole article.
        if not row["paragraph"] and article and sum(len(r["text"]) for r in found) < len(row["text"]) / 2:
            found = article
        text = " ".join(f"{r['paragraph']}. {r['text']}" if found is article and r["paragraph"] else r["text"] for r in found)
        # shortcut: numbered lists can be cut wrongly in English, so very different lengths count as missing (about 10 of 5,686)
        if not 0.45 < len(text) / max(len(row["text"]), 1) < 2.1:
            return "", ""
        return found[0]["title"], text
