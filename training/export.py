"""Make the passage vectors for the app, and score how many candidates need reranking.

python export.py EMBED_MODEL RERANKER
"""

import json
import sys

import numpy as np
import torch
from sentence_transformers import CrossEncoder

from common import OUT
from train import Corpus, embed, load, metrics, prompts_for, questions

DEPTHS = (0, 5, 10, 20, 30, 50)

corpus = Corpus()
asked = [q for q in questions(corpus) if q["split"] != "train"]
model = load(sys.argv[1])
prompts = prompts_for(sys.argv[1])
docs = embed(model, corpus.texts, prompts["passage"])
np.savez(OUT / "vectors.npz", vectors=docs.cpu().numpy().astype(np.float16), owner=corpus.owner,
         texts=np.array("\0".join(corpus.texts)))

scores = (embed(model, [q["question"] for q in asked], prompts["question"]) @ docs.T).cpu().numpy()
found = [corpus.ranking(s, q["on"])[:max(DEPTHS)] for q, s in zip(asked, scores)]
cross = CrossEncoder(sys.argv[2], max_length=768, device="cuda", model_kwargs={"dtype": torch.float32})
pairs = [(q["question"], corpus.texts[i]) for q, f in zip(asked, found) for i in f]
flat = iter(cross.predict(pairs, batch_size=256, show_progress_bar=False).tolist())
rated = [[next(flat) for _ in f] for f in found]

result = {}
for depth in DEPTHS:
    groups = {}
    for q, f, r in zip(asked, found, rated):
        order = [i for _, i in sorted(zip(r[:depth], f[:depth]), reverse=True)] + f[depth:]
        rank = next((n for n, i in enumerate(order) if corpus.owner[i] == q["gold"]), None)
        groups.setdefault(f"{q['split']}/{q['kind']}", []).append(rank)
    result[depth] = {g: metrics(r) for g, r in sorted(groups.items())}
    print(depth, {g: (m["recall@1"], m["recall@5"], m["mrr@10"]) for g, m in result[depth].items()})
(OUT / "depth.json").write_text(json.dumps(result, indent=1))
print("EXPORT DONE", len(corpus.texts), "pieces")
