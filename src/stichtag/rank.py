"""Search by meaning with our two trained models: one finds candidates, the other puts them in order."""

import os
import sqlite3
from collections.abc import Iterator
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

DEPTH = 10  # reranking 50 was not better on the dev questions, see results/depth.json


class Net:
    def __init__(self, folder: Path, max_length: int, threads: int):
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(folder / "model.onnx", options, providers=["CPUExecutionProvider"])

    def __call__(self, texts: list) -> np.ndarray:
        encoded = self.tokenizer.encode_batch(texts)
        return self.session.run(None, {"input_ids": np.array([e.ids for e in encoded], dtype=np.int64),
                                       "attention_mask": np.array([e.attention_mask for e in encoded], dtype=np.int64)})[0]


class Ranker:
    def __init__(self, con: sqlite3.Connection, folder: Path, threads: int = 0):
        threads = threads or max(1, (os.cpu_count() or 2) // 2)
        saved = np.load(folder / "vectors.npz")
        self.vectors, self.owner = saved["vectors"].astype(np.float32), saved["owner"]
        self.texts = str(saved["texts"]).split("\0")
        self.rows = {r["id"]: r for r in con.execute("SELECT * FROM provision")}
        if any(i not in self.rows or t.split("\n", 1)[1] not in self.rows[i]["text"] for i, t in zip(self.owner.tolist(), self.texts)):
            raise SystemExit("The law database changed since the vectors were made. Run training/export.py again.")
        rows = [self.rows[i] for i in self.owner.tolist()]
        self.start = np.array([r["valid_from"] for r in rows])
        self.end = np.array([r["valid_to"] or "9999" for r in rows])
        self.act = np.array([r["act"] for r in rows])
        self.embed, self.cross = Net(folder / "embed", 512, threads), Net(folder / "rerank", 768, threads)
        self.vector = lru_cache(256)(lambda question: self.embed(["query: " + question])[0])

    def find(self, question: str, on: date, act: str | None = None) -> list[int]:
        """Piece numbers, best first, one per paragraph."""
        scores, day = self.vectors @ self.vector(question), on.isoformat()
        valid = (self.start <= day) & (self.end > day) & ((self.act == act) if act else True)
        found: dict[int, int] = {}
        for i in np.argsort(-np.where(valid, scores, -np.inf))[:valid.sum()].tolist():
            found.setdefault(int(self.owner[i]), i)
            if len(found) == DEPTH:
                break
        return list(found.values())

    def rate(self, question: str, found: list[int]) -> Iterator[tuple[int, float]]:
        """One at a time, so the app can show progress and stop early."""
        for i in found:
            yield i, float(self.cross([(question, self.texts[i])])[0])

    def search(self, question: str, on: date, act: str | None = None, k: int = 5) -> list[sqlite3.Row]:
        rated = sorted(self.rate(question, self.find(question, on, act)), key=lambda x: -x[1])
        return [self.rows[int(self.owner[i])] for i, _ in rated[:k]]
