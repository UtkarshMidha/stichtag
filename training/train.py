"""Score and train the search models.

python train.py baseline MODEL
python train.py embed MODEL LR HARD(0|1)
python train.py rerank LR NEGATIVES        (reranks the best embedding model)
python train.py combine MODEL RERANKER     (scores any pair, no training)
python train.py bm25                       (keyword search)
"""

import json
import random
import re
import sqlite3
import sys
import time

import numpy as np
import torch
from datasets import Dataset
from sentence_transformers import (CrossEncoder, SentenceTransformer, SentenceTransformerTrainer,
                                   SentenceTransformerTrainingArguments)
from sentence_transformers.cross_encoder import CrossEncoderTrainer, CrossEncoderTrainingArguments
from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss
from sentence_transformers.losses import CachedMultipleNegativesRankingLoss
from transformers import TrainerCallback

from common import OUT, label, pieces, progress, provisions, read

RERANKER, EPOCHS, DEPTH = "BAAI/bge-reranker-v2-m3", 3, 50


def prompts_for(model: str) -> dict[str, str]:
    if "e5" in model:
        return {"question": "query: ", "passage": "passage: "}
    if "Qwen3" in model:
        return {"question": "Instruct: Given a question about EU law, retrieve the provision that answers it\nQuery:", "passage": ""}
    return {"question": "", "passage": ""}


class Corpus:
    """All pieces of all versions. A search only sees versions in the text on the question's date."""

    def __init__(self):
        self.rows = {r["id"]: r for r in provisions()}
        self.owner, self.texts = [], []
        for r in self.rows.values():
            for p in pieces(r["text"]):
                self.owner.append(r["id"])
                self.texts.append(f"{label(r)}\n{p}")
        self.owner = np.array(self.owner)
        self.start = np.array([self.rows[i]["valid_from"] for i in self.owner])
        self.end = np.array([self.rows[i]["valid_to"] or "9999" for i in self.owner])

    def key(self, i: int) -> tuple:
        return tuple(self.rows[i][k] for k in ("act", "article", "paragraph"))

    def ranking(self, scores: np.ndarray, on: str | None) -> list[int]:
        """Piece indexes, best first, one per paragraph version."""
        if on:
            scores = np.where((self.start <= on) & (self.end > on), scores, -np.inf)
        order = np.argsort(-scores)[:DEPTH * 8]
        seen, out = set(), []
        for i in order:
            if scores[i] > -np.inf and self.owner[i] not in seen:
                seen.add(self.owner[i])
                out.append(int(i))
        return out


def questions(corpus: Corpus) -> list[dict]:
    out = []
    for path in sorted(OUT.glob("judge-*.jsonl")):
        for r in read(path):
            # Training tolerates partial answers, scoring does not.
            if r["keep"] and (r["split"] == "train" or r["relevance"] == 3):
                for gold in [r["id"]] + ([r["new_id"]] if r["kind"] == "change" else []):
                    out.append({"question": r["question"], "gold": gold, "kind": r["kind"], "split": r["split"], "text": r["text"], "on": corpus.rows[gold]["valid_from"]})
    return out


def metrics(ranks: list[int | None]) -> dict:
    n = max(len(ranks), 1)
    return {"n": len(ranks), **{f"recall@{k}": round(sum(r is not None and r < k for r in ranks) / n, 4) for k in (1, 5, 10)},
            "mrr@10": round(sum(1 / (r + 1) for r in ranks if r is not None and r < 10) / n, 4)}


def evaluate(corpus: Corpus, asked: list[dict], scores: np.ndarray, rerank=None) -> dict:
    found = [corpus.ranking(s, q["on"])[:DEPTH] for q, s in zip(asked, scores)]
    if rerank:
        found = rerank(asked, found)
    ranks = [next((n for n, i in enumerate(f) if corpus.owner[i] == q["gold"]), None) for q, f in zip(asked, found)]
    result = {}
    for group in sorted({(q["split"], q["kind"]) for q in asked}):
        result["/".join(group)] = metrics([r for q, r in zip(asked, ranks) if (q["split"], q["kind"]) == group])
    # Without the date filter: how often is the best-ranked version of the right paragraph an outdated or future one?
    wrong = total = 0
    for q, s in zip(asked, scores):
        if q["kind"] == "change":
            first = next((i for i in corpus.ranking(s, None) if corpus.key(corpus.owner[i]) == corpus.key(q["gold"])), None)
            if first is not None:
                total, wrong = total + 1, wrong + (corpus.owner[first] != q["gold"])
    result["no_date_filter"] = {"n": total, "wrong_version": round(wrong / max(total, 1), 4)}
    return result


def embed(model: SentenceTransformer, texts: list[str], prompt: str) -> torch.Tensor:
    with torch.autocast("cuda", dtype=torch.bfloat16):
        return model.encode(texts, prompt=prompt, batch_size=128, normalize_embeddings=True, convert_to_tensor=True, show_progress_bar=False).float()


def similarity(model: SentenceTransformer, prompts: dict, corpus: Corpus, asked: list[dict]) -> np.ndarray:
    docs = embed(model, corpus.texts, prompts["passage"])
    return (embed(model, [q["question"] for q in asked], prompts["question"]) @ docs.T).cpu().numpy()


def keyword_scores(corpus: Corpus, asked: list[dict]) -> np.ndarray:
    con = sqlite3.connect(":memory:")
    con.execute("CREATE VIRTUAL TABLE t USING fts5(text)")
    con.executemany("INSERT INTO t (rowid, text) VALUES (?, ?)", enumerate(corpus.texts))
    scores = np.full((len(asked), len(corpus.texts)), -np.inf, dtype=np.float32)
    for n, q in enumerate(asked):
        words = " OR ".join(f'"{w}"' for w in re.findall(r"\w+", q["question"]))
        for i, score in con.execute("SELECT rowid, -bm25(t) FROM t WHERE t MATCH ?", (words,)):
            scores[n, i] = score
    return scores


def load(name: str, training: bool = False) -> SentenceTransformer:
    # Weights must be float32 for training: small updates are rounded away in bfloat16.
    model = SentenceTransformer(name, model_kwargs={"dtype": torch.float32 if training else torch.bfloat16}, device="cuda")
    model.max_seq_length = min(768, model.max_seq_length)  # e5 cannot read more than 512
    return model


class Report(TrainerCallback):
    def __init__(self, name):
        self.name = name

    def on_log(self, args, state, control, logs=None, **kwargs):
        progress(self.name, state.global_step, state.max_steps, f"loss {(logs or {}).get('loss', '-')}")


def arguments(cls, name: str, lr: float, batch: int, **extra):
    return cls(output_dir=str(OUT / "tmp" / name), num_train_epochs=EPOCHS, per_device_train_batch_size=batch, learning_rate=lr,
               warmup_ratio=0.1, bf16=True, logging_steps=10, save_strategy="no", report_to="none", dataloader_num_workers=4, seed=0, **extra)


def main() -> None:
    mode, *rest = sys.argv[1:]
    name = "-".join([mode] + [a.split("/")[-1] for a in rest])
    target = OUT / "results" / f"{name}.json"
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    progress(name, 0, 1, "starting")
    began, corpus = time.time(), Corpus()
    asked = questions(corpus)
    train, held = [q for q in asked if q["split"] == "train"], [q for q in asked if q["split"] != "train"]
    rng = random.Random(0)
    base = rest[0] if mode != "rerank" and rest else None

    if mode == "rerank":
        best = max((json.loads(p.read_text()) for p in target.parent.glob("embed-*.json")), key=lambda r: r["dev"])
        base, model = best["base"], load(str(OUT.parent / best["path"]))
    elif mode != "bm25":
        model = load(base, training=mode == "embed")
    prompts = prompts_for(base or "")

    def negatives(count: int) -> list[list[str]]:
        """Similar paragraphs of the same day. The top 3 are skipped: they may answer the question too."""
        out = []
        docs = embed(model, corpus.texts, prompts["passage"])
        for i in range(0, len(train), 2000):  # in parts: the full score table would not fit in memory
            part = train[i:i + 2000]
            for q, s in zip(part, (embed(model, [q["question"] for q in part], prompts["question"]) @ docs.T).cpu().numpy()):
                near = [j for j in corpus.ranking(s, q["on"])[:DEPTH] if corpus.owner[j] != q["gold"]][3:]
                out.append([corpus.texts[j] for j in rng.sample(near, min(count, len(near)))])
        return out

    passages = [f"{label(corpus.rows[q['gold']])}\n{q['text']}" for q in train]
    rerank = path = None
    if mode == "embed":
        lr, hard = float(rest[1]), rest[2] == "1"
        data = {"question": [q["question"] for q in train], "passage": passages}
        if hard:
            data["negative"] = [n[0] for n in negatives(1)]
        SentenceTransformerTrainer(
            model=model, train_dataset=Dataset.from_dict(data), loss=CachedMultipleNegativesRankingLoss(model, mini_batch_size=32), callbacks=[Report(name)],
            args=arguments(SentenceTransformerTrainingArguments, name, lr, 128, batch_sampler="no_duplicates",
                           prompts={"question": prompts["question"], "passage": prompts["passage"], "negative": prompts["passage"]}),
        ).train()
        path = str(OUT / "models" / name)
        model.save_pretrained(path)
    elif mode in ("rerank", "combine"):
        lr, count = (float(rest[0]), int(rest[1])) if mode == "rerank" else (0, 0)
        cross = CrossEncoder(RERANKER if mode == "rerank" else rest[1], max_length=768, device="cuda", model_kwargs={"dtype": torch.float32})
        if count:  # 0 scores the untrained reranker
            data = {"question": [], "passage": [], "label": []}
            for q, good, bad in zip(train, passages, negatives(count)):
                for text, y in [(good, 1.0)] + [(b, 0.0) for b in bad]:
                    data["question"].append(q["question"]), data["passage"].append(text), data["label"].append(y)
            CrossEncoderTrainer(
                model=cross, train_dataset=Dataset.from_dict(data), callbacks=[Report(name)],
                loss=BinaryCrossEntropyLoss(cross, pos_weight=torch.tensor(float(count))),
                args=arguments(CrossEncoderTrainingArguments, name, lr, 64),
            ).train()
            path = str(OUT / "models" / name)
            cross.save_pretrained(path)

        def rerank(asked, found):
            pairs = [(q["question"], corpus.texts[i]) for q, f in zip(asked, found) for i in f]
            scores = iter(cross.predict(pairs, batch_size=256, show_progress_bar=False).tolist())
            return [[i for _, i in sorted(((next(scores), i) for i in f), reverse=True)] for f in found]

    result = evaluate(corpus, held, keyword_scores(corpus, held) if mode == "bm25" else similarity(model, prompts, corpus, held), rerank)
    dev = result["dev/plain"]["mrr@10"]
    minutes = round((time.time() - began) / 60, 1)
    target.write_text(json.dumps({"name": name, "base": base, "path": path and f"out/models/{name}", "dev": dev, "minutes": minutes, "train_questions": len(train), **result}, indent=1))
    progress(name, 1, 1, f"finished in {minutes} min, dev MRR {dev}")


if __name__ == "__main__":
    main()
