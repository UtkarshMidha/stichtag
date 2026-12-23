"""Score the app's own search code on the held-out questions, in parallel parts.

python check_app.py PART PARTS THREADS     then: python check_app.py join
"""

import json
import sys
import time
from datetime import date

from common import OUT, progress
from stichtag.rank import Ranker
from stichtag.search import connect
from train import Corpus, metrics, questions

if sys.argv[1] == "join":
    groups, times = {}, []
    for f in OUT.glob("tmp/app-*.json"):
        for group, rank, seconds in json.loads(f.read_text()):
            groups.setdefault(group, []).append(rank)
            times.append(seconds)
    result = {g: metrics(r) for g, r in sorted(groups.items())}
    (OUT / "app.json").write_text(json.dumps(result, indent=1))
    print("APP", sum(map(len, groups.values())), result)
else:
    part, parts, threads = map(int, sys.argv[1:])
    ranker = Ranker(connect(OUT.parent / "stichtag.db"), OUT / "app", threads)
    asked, out = [q for q in questions(Corpus()) if q["split"] != "train"][part::parts], []
    for n, q in enumerate(asked):
        began = time.time()
        got = [r["id"] for r in ranker.search(q["question"], date.fromisoformat(q["on"]), k=10)]
        out.append((f"{q['split']}/{q['kind']}", got.index(q["gold"]) if q["gold"] in got else None, time.time() - began))
        if n % 20 == 0:
            progress(f"app-{part}", n, len(asked))
    (OUT / "tmp" / f"app-{part}.json").write_text(json.dumps(out))
