"""Speed on one GPU: our small model against the 8B model, and one full search."""

import json
import sys
import time

import numpy as np
import torch
from sentence_transformers import CrossEncoder

from common import OUT
from train import Corpus, embed, load, prompts_for, questions

ours, reranker = sys.argv[1:]
corpus = Corpus()
asked = [q["question"] for q in questions(corpus) if q["split"] != "train"][:300]
result = {"gpu": torch.cuda.get_device_name(0)}


def timed(run, warm=10):
    times = []
    for q in asked:
        began = time.perf_counter()
        run(q)
        torch.cuda.synchronize()
        times.append(1000 * (time.perf_counter() - began))
    return {"p50_ms": round(float(np.percentile(times[warm:], 50)), 1), "p95_ms": round(float(np.percentile(times[warm:], 95)), 1)}


for name in (ours, "Qwen/Qwen3-Embedding-8B"):
    model, prompts = load(name), prompts_for(name)
    embed(model, corpus.texts[:256], prompts["passage"])
    torch.cuda.reset_peak_memory_stats()
    began = time.perf_counter()
    docs = embed(model, corpus.texts, prompts["passage"])
    torch.cuda.synchronize()
    row = {"passages_per_s": round(len(corpus.texts) / (time.perf_counter() - began)), "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 1),
           "parameters_m": round(sum(p.numel() for p in model.parameters()) / 1e6), "question": timed(lambda q: embed(model, [q], prompts["question"]))}
    if name == ours:
        cross = CrossEncoder(reranker, max_length=768, device="cuda", model_kwargs={"dtype": torch.bfloat16})

        def full(q):
            near = torch.topk(embed(model, [q], prompts["question"]) @ docs.T, 10).indices[0].tolist()
            cross.predict([(q, corpus.texts[i]) for i in near], show_progress_bar=False)
        row["full_search_10"] = timed(full)
        del cross
    result[name.split("/")[-1]] = row
    del model, docs
    torch.cuda.empty_cache()
(OUT / "speed.json").write_text(json.dumps(result, indent=1))
print("SPEED", result)
