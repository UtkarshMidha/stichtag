"""Print the results table, best dev score first. Choose by dev, never by the test columns."""

import json
from pathlib import Path

GROUPS = ["test_new_article/plain", "test_new_law/plain", "test_new_article/change", "test_new_law/change"]
scores = [json.loads(p.read_text()) for p in (Path(__file__).parent.parent / "results").glob("*.json")]
runs = [r for r in scores if "dev" in r]  # other files hold speed and app checks
print("| Run | Dev MRR@10 | " + " | ".join(f"{g} R@1 / R@5 / MRR" for g in GROUPS) + " |")
print("|---" * (len(GROUPS) + 2) + "|")
for r in sorted(runs, key=lambda r: -r["dev"]):
    cells = [f"{r[g]['recall@1']:.3f} / {r[g]['recall@5']:.3f} / {r[g]['mrr@10']:.3f}" for g in GROUPS]
    print(f"| {r['name']} | {r['dev']:.3f} | " + " | ".join(cells) + " |")
