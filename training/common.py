"""Shared by all training steps: data split, text pieces, and progress files."""

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "out"
TEST_ACTS = {"MDR", "LMIV"}  # laws never seen in training
PIECE = 1500


def split_of(act: str, article: str) -> str:
    """Split by whole article, so no version or paragraph of a test article is trained on."""
    if act in TEST_ACTS:
        return "test_new_law"
    bucket = int(hashlib.sha256(f"{act}:{article}".encode()).hexdigest(), 16) % 100
    return "test_new_article" if bucket < 10 else "dev" if bucket < 15 else "train"


def pieces(text: str) -> list[str]:
    """Cut long paragraphs (CRR Art. 4 has 60,000 characters) at sentence or list-item ends."""
    out, current = [], ""
    for part in re.split(r"(?<=[.;:]) ", text):
        if current and len(current) + len(part) > PIECE:
            out.append(current)
            current = part
        else:
            current = f"{current} {part}".strip()
    return out + [current] if current else out


def provisions() -> list[dict]:
    con = sqlite3.connect(next(p for p in (HERE / "stichtag.db", HERE / "data/stichtag.db") if p.exists()))
    con.row_factory = sqlite3.Row
    return [{**r, "split": split_of(r["act"], r["article"])} for r in con.execute("SELECT * FROM provision ORDER BY id")]


def label(row: dict) -> str:
    paragraph = f" Abs. {row['paragraph']}" if row["paragraph"] else ""
    return f"{row['act']} Art. {row['article']}{paragraph} {row['title']}"


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    part.replace(path)


def progress(name: str, done: int, total: int, info: str = "") -> None:
    folder = HERE / "progress"
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(f"{time.strftime('%H:%M:%S')}  {name:<28} {done:>6}/{total:<6} {100 * done // max(total, 1):>3}%  {info}\n")
