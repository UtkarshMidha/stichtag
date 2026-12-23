"""Write German questions for the paragraphs, then let a second model reject bad ones.

python questions.py write|judge SHARD SHARDS [LIMIT]
"""

import json
import random
import re
import sys

from vllm import LLM, SamplingParams
from vllm.sampling_params import StructuredOutputsParams

from common import OUT, label, pieces, progress, provisions, read, write

WRITER, JUDGE = "Qwen/Qwen3.8-27B", "google/gemma-4-31B-it"
STYLES = ["ein Laie, der sein Problem in Alltagssprache schildert", "eine Fachkraft in einem Unternehmen",
          "eine Juristin mit präziser Fachsprache", "eine kurze Stichwortsuche ohne ganzen Satz"]
WRITE = """Du erstellst Testfragen für eine Suchmaschine für EU-Recht.

Fundstelle: {label}
Text: {text}

Schreibe bis zu {n} verschiedene deutsche Suchanfragen, deren Antwort in diesem Text steht. Fragesteller der Reihe nach: {styles}.
Regeln:
- Jede Anfrage muss ohne den Text verständlich sein. Nenne das Thema konkret, schreibe nie "dieser Artikel" oder "dieser Text".
- Nenne keine Artikel-, Absatz- oder Anhangsnummern.
- Frage nur nach dem, was der Text wirklich regelt. Erfinde keine Einzelheiten und keine Sonderfälle, die er nicht behandelt.
- Schreibe lieber weniger Anfragen als gekünstelte. Halte jede kurz, höchstens ein bis zwei Sätze.
- Übernimm keine langen Formulierungen wörtlich, nutze eigene Wörter.
- Wenn der Text keinen eigenen Inhalt hat (z. B. nur "gestrichen"), gib eine leere Liste zurück."""
CHANGE = """Ein Absatz des EU-Rechts wurde geändert.

Fundstelle: {label}
ALT: {old}
NEU: {new}

Wenn sich der Inhalt geändert hat, schreibe genau eine deutsche Frage, deren Antwort nach ALT anders lautet als nach NEU.
Die Frage muss ohne den Text verständlich sein und darf weder Artikelnummern noch die Änderung noch ein Datum der Fassung erwähnen.
Gib außerdem beide kurzen Antworten an. Bei rein sprachlichen Änderungen setze changed auf false."""
CHECK = """Prüfe, ob ein Text der richtige Treffer für eine Suchanfrage in einer Suchmaschine für EU-Recht ist.

Fundstelle: {label}
Text: {text}

Anfrage: {question}

relevance: 3 = der Text beantwortet die Anfrage direkt; 2 = er enthält die maßgebliche Regel, auch wenn Einzelheiten offenbleiben; 1 = nur gleiches Thema, die Antwort fehlt; 0 = passt nicht oder die Anfrage unterstellt etwas Falsches.
standalone: Versteht eine sachkundige Person ohne den Text, wonach gesucht wird? Stichwortsuchen sind erlaubt."""


def obj(**fields) -> dict:
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


NUMBERED = re.compile(r"\b(Art\.|Artikels?|Artikeln|Abs\.|Abs[aä]tz\w*|Anhang\w*)\s*[\dIVX]", re.I)
SPOILER = re.compile(r"Fassung|geändert|Änderung|bisher|früher|mittlerweile", re.I)
TEXT, BOOL = {"type": "string", "maxLength": 400}, {"type": "boolean"}


def tasks() -> list[dict]:
    by_key: dict[tuple, list[dict]] = {}
    for row in provisions():
        by_key.setdefault((row["act"], row["article"], row["paragraph"]), []).append(row)
    out = []
    for versions in by_key.values():
        last = versions[-1]
        train = last["split"] == "train"
        parts = [p for p in pieces(last["text"]) if len(p) > 80]
        for part in parts if train else parts[:2]:
            out.append({"kind": "plain", "id": last["id"], "split": last["split"], "label": label(last), "text": part, "n": min(8, max(3, len(part) // 100)) if train else 2})
        if not train:
            for old, new in zip(versions, versions[1:]):
                if len(old["text"]) + len(new["text"]) < 12000:
                    out.append({"kind": "change", "id": old["id"], "new_id": new["id"], "split": last["split"], "label": label(new), "old": old["text"], "new": new["text"]})
    random.Random(0).shuffle(out)
    return out


def ask(llm: LLM, name: str, prompts: list[str], schemas: list[dict], temperature: float) -> list[dict | None]:
    answers = []
    for i in range(0, len(prompts), 256):
        params = [SamplingParams(temperature=temperature, max_tokens=1500, seed=i, structured_outputs=StructuredOutputsParams(json=s)) for s in schemas[i:i + 256]]
        chats = [[{"role": "user", "content": p}] for p in prompts[i:i + 256]]
        for r in llm.chat(chats, params, use_tqdm=False, chat_template_kwargs={"enable_thinking": False}):
            try:
                answers.append(json.loads(r.outputs[0].text))
            except json.JSONDecodeError:  # cut off at max_tokens
                answers.append(None)
        progress(name, len(answers), len(prompts), f"{sum(a is None for a in answers)} unreadable")
    return answers


def main() -> None:
    step, shard, shards = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else None
    name, target = f"{step}-{shard}", OUT / f"{step}-{shard}.jsonl"
    if target.exists():
        return
    progress(name, 0, 1, "loading model")
    llm = LLM(WRITER if step == "write" else JUDGE, max_model_len=16384, gpu_memory_utilization=0.9, limit_mm_per_prompt={"image": 0, "video": 0})
    rows = []
    if step == "write":
        todo = tasks()[shard::shards][:limit]
        prompts, schemas = [], []
        for t in todo:
            if t["kind"] == "plain":
                styles = [STYLES[k % 4] for k in range(t["n"])] if t["split"] == "train" else random.Random(t["id"]).sample(STYLES, 2)
                prompts.append(WRITE.format(**t, styles="; ".join(styles)))
                schemas.append(obj(questions={"type": "array", "items": TEXT, "maxItems": t["n"]}))
            else:
                prompts.append(CHANGE.format(**t))
                schemas.append(obj(changed=BOOL, question=TEXT, old_answer=TEXT, new_answer=TEXT))
        for t, a in zip(todo, ask(llm, name, prompts, schemas, 0.7)):
            base = {k: t[k] for k in ("kind", "id", "split", "label")}
            if a and t["kind"] == "plain":
                rows += [{**base, "text": t["text"], "question": q} for q in dict.fromkeys(a["questions"]) if len(q) > 8 and not NUMBERED.search(q)]
            elif a and a["changed"] and not NUMBERED.search(a["question"]) and not SPOILER.search(a["question"]):
                rows.append({**base, "new_id": t["new_id"], "text": t["old"], "new_text": t["new"], **a})
    else:
        found = read(OUT / f"write-{shard}.jsonl")
        schema = obj(relevance={"type": "integer", "enum": [0, 1, 2, 3]}, standalone=BOOL)
        verdicts = ask(llm, name, [CHECK.format(**r) for r in found], [schema] * len(found), 0.0)
        # A changed paragraph must answer the question in both wordings.
        changed = [r for r in found if r["kind"] == "change"]
        second = iter(ask(llm, name + "-new", [CHECK.format(**{**r, "text": r["new_text"]}) for r in changed], [schema] * len(changed), 0.0))
        for r, v in zip(found, verdicts):
            both = [v, next(second)] if r["kind"] == "change" else [v]
            rows.append({**r, "relevance": v and v["relevance"], "keep": all(b and b["relevance"] >= 2 and b["standalone"] for b in both)})
    write(target, rows)
    progress(name, 1, 1, f"finished, {len(rows)} rows" + (f", {sum(r['keep'] for r in rows)} kept" if step == "judge" else ""))


if __name__ == "__main__":
    main()
