---
language: de
license: mit
base_model: intfloat/multilingual-e5-large
library_name: sentence-transformers
pipeline_tag: sentence-similarity
tags: [legal, german, eu-law]
---

# Stichtag e5-large

**[Code and app on GitHub](https://github.com/UtkarshMidha/stichtag)** · [Demo video](https://huggingface.co/UtkarshMidha/stichtag-app)

Finds paragraphs of EU law in German. Trained on 18,133 synthetic questions about CRR, REACH and DSGVO, 3 epochs, learning rate 5e-5.

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("UtkarshMidha/stichtag-e5-large")
question = model.encode("query: Wie schnell muss ich eine Datenpanne melden?")
passage = model.encode("passage: DSGVO Art. 33 Abs. 1 Meldung von Verletzungen ...\nIm Falle einer Verletzung ...")
```

The prefixes `query: ` and `passage: ` are required. Maximum 512 tokens.

## Results

Right paragraph first, on 1,413 questions about two laws (MDR, LMIV) that were not in the training data:

| Search | Recall@1 |
|---|---|
| BM25 | 49% |
| multilingual-e5-large, untrained | 74% |
| Qwen3-Embedding-8B, untrained | 79% |
| Stichtag e5-large | 81% |
| Stichtag e5-large + Stichtag reranker | 90% |

## Limits

Training and test questions were written by the same AI model (Qwen3.8-27B, checked by Gemma 4 31B), so results with real
questions may be lower. Only tested on five EU laws in German. Not legal advice.

Training text: EUR-Lex, © European Union, CC BY 4.0, split into paragraphs.
