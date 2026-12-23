---
language: de
license: other
license_name: mit-apache-2.0-cc-by-4.0
tags: [legal, german, eu-law, onnx]
---

# Stichtag app models

**[Code and app on GitHub](https://github.com/UtkarshMidha/stichtag)**

<video controls src="https://huggingface.co/UtkarshMidha/stichtag-app/resolve/main/demo.mp4"></video>

8-bit ONNX versions of both Stichtag models, and vectors of 6,934 text pieces from five EU laws. For the Stichtag app: put them in `data/models`.

- `embed/`: based on intfloat/multilingual-e5-large (MIT)
- `rerank/`: based on BAAI/bge-reranker-v2-m3 (Apache-2.0)
- `vectors.npz`: includes the law texts from EUR-Lex, © European Union, CC BY 4.0, split into paragraphs

| Right paragraph first | New articles (702) | Unseen laws (1,413) | Changed rules, new articles (104) | Changed rules, unseen laws (64) |
|---|---|---|---|---|
| Full-size models, 50 candidates | 91% | 90% | 87% | 88% |
| **App: 8-bit models, 10 candidates** | 92% | 89% | 84% | 91% |

## Limits

Training and test questions were written by the same AI model (Qwen3.8-27B, checked by Gemma 4 31B), so results with real
questions may be lower. Only tested on five EU laws in German. Not legal advice.

Training text: EUR-Lex, © European Union, CC BY 4.0, split into paragraphs.
