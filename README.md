# ⚖️ Stichtag

> Ask what the law said. On any day.

**Built by [Utkarsh Midha (@UtkarshMidha)](https://github.com/UtkarshMidha)** · Search in EU law as it stood on a given date, with two models trained for the job

**🤗 Models:** [search model](https://huggingface.co/UtkarshMidha/stichtag-e5-large) · [reranker](https://huggingface.co/UtkarshMidha/stichtag-reranker) · [small versions for the app](https://huggingface.co/UtkarshMidha/stichtag-app) · **[🎬 Demo video](#-demo-video)** · **[🚀 Quick start](#-quick-start)** · **[📊 Results](#-results)**

## 💭 Imagine this

You make medical devices, and one of your certificates still comes from the old
rules. Until when may you sell the device?

- Ask in **May 2022**, and the law says **26 May 2024**.
- Ask in **May 2026**, and it says **31 December 2027 or 2028**, depending on the risk class.

Both answers are right, each for its day. An ordinary search gives you today's
text or a mix of both. That is a problem when you check an old contract, an old
decision, or what applied when something went wrong.

**Stichtag searches the law of one day.** (*Stichtag* is German for "reference
date".) You pick the day and ask in your own words. It finds the paragraph and
shows you what changed.

![Stichtag: the same question on two dates. In May 2022 the first result is MDR Art. 120(3), in May 2026 it is Art. 120(3a)](docs/media/demo.webp)

*One question, two dates, two right answers. Recorded on a laptop without a graphics card.*

## 🎬 Demo video

https://github.com/user-attachments/assets/4f44a109-6012-4bba-b1c8-e2e9e09e1509

*2:01 with voiceover and captions · [video file](docs/media/demo_compressed.mp4) · [script](docs/voiceover-script.md)*

## 📊 Results

How often the right paragraph comes **first**, on 2,283 test questions the models never saw in training:

| Search | Laws not in training (1,413) | New articles (702) | Changed rules, new articles (104) | Changed rules, laws not in training (64) |
| :-- | --: | --: | --: | --: |
| Keyword search (BM25) | 49% | 53% | 67% | 78% |
| multilingual-e5-large, untrained | 74% | 71% | 66% | 70% |
| Qwen3-Embedding-8B, untrained | 79% | 76% | 74% | 78% |
| 8B + bge-reranker-v2-m3, untrained | 83% | 81% | 82% | 86% |
| Our search model alone | 81% | 86% | 67% | 70% |
| **Our search model + our reranker** | **90%** | **91%** | **87%** | **88%** |
| **The same in the app** (8-bit, laptop) | **89%** | **92%** | **84%** | **91%** |

With our reranker, the small search model does about as well as the 8B model with the same
reranker (90% on laws not in training, 91% on new articles), but needs far less:

| On one NVIDIA H200 | Our search model | Qwen3-Embedding-8B |
| :-- | --: | --: |
| Passages read per second | **1,468** | 89 |
| GPU memory | **3.3 GB** | 28 GB |

A full search takes 39 ms on the H200. On a laptop without a graphics card, first
results appear after about 0.2 s and the final order after about 3 s.

**Read these numbers with care.** The same AI wrote the training and the test questions, which probably flatters
our models. The two groups with changed rules are small. The 8B model was not trained.
All 23 runs: [`results/table.md`](results/table.md) · speed: [`results/speed.json`](results/speed.json).

## ✨ Key features

- **One date, one law.** Only wording valid on your day is searched, so old and new text never mix.
- **Ask in your own words.** The models search by meaning. "Datenpanne" finds the article on a "personal data breach".
- **A lens into the past.** Move it over a paragraph to read what stood there before the change.
- **You can watch it think.** First results appear at once, then the reranker reads them one by one and reorders the list.
- **Glass city of laws.** A 3D timeline with one block per version. Taller blocks mean more changed paragraphs.
- **German and English.** The page and the law texts switch instantly, using the official English versions.
- **Runs on your laptop.** No graphics card, no cloud, no API key. Your questions never leave your computer.
- **Admits gaps.** Where a version is missing or a law did not exist yet, it says so instead of showing the wrong text.

| Lens: what the paragraph said before | Light mode, in German |
| :-- | :-- |
| ![The lens over a changed paragraph shows the old wording](docs/media/lens.webp) | ![Start page in light mode and German](docs/media/light.webp) |

## ⚙️ How it works

**The date decides first, the models second.** Wording that was not valid on your day is
removed before any model ranks anything, so no model can bring it back.

```mermaid
flowchart LR
    Q["❓ Question<br/>+ 📅 date"] --> F["Keep only wording<br/>valid on that day"]
    F --> E["🔎 Search model<br/>finds 10 candidates<br/>by meaning"]
    E --> R["🧠 Reranker<br/>reads question and<br/>paragraph together"]
    R --> A["✅ Best paragraph<br/>+ all its versions<br/>+ what changed"]
```

The laws come from EUR-Lex as 107 dated versions per language. Stichtag splits them into paragraphs and
joins neighbouring versions with the same wording. That leaves 5,686 paragraph versions, each with a first and a last day.

## 🧠 How the models were trained

```mermaid
flowchart LR
    L["📚 Paragraphs from<br/>5 EU laws"] --> W["✍️ Qwen3.8-27B<br/>writes questions"]
    W --> J["🧐 Gemma 4 31B<br/>rejects bad ones"]
    J --> D["20,840 questions"]
    D --> T["🏋️ 18,133 to train<br/>CRR, REACH, DSGVO"]
    D --> H["🔒 The rest to choose<br/>and test, incl. all of<br/>MDR and LMIV"]
    T --> M["15 training runs<br/>on 4 × H200"]
    M --> B["🏆 Best pair, chosen<br/>without the test set"]
    H --> B
```

- **Two laws held out completely.** The models never trained on MDR or LMIV, so the test shows whether they handle a new law.
- **15 runs in 1 h 22 min** on 4 NVIDIA H200: 12 search models from 3 base models, and 3 rerankers.
- **The reranker brings most of the gain**, above all where the wording of a rule changed (67% → 87%).
- **What did not help:** training the search models with extra-hard wrong answers.
- **Small enough for a laptop:** both models were reduced to 8 bits (1.1 GB together).

## 🧱 Technology stack

- **Models:** multilingual-e5-large and bge-reranker-v2-m3, trained with Sentence Transformers and PyTorch, run with ONNX Runtime
- **Questions:** Qwen3.8-27B and Gemma 4 31B on vLLM
- **App:** Python 3.12, FastAPI with streamed results, SQLite with full-text search, uv
- **Page:** plain JavaScript without a build step, three.js with own shaders, Motion

## 📁 Repository structure

```text
.
├── src/stichtag/
│   ├── fetch.py · parse.py · corpus.py    download, split into paragraphs, build timelines
│   ├── search.py · rank.py                keyword search; search model and reranker
│   ├── english.py                         official English wording for each result
│   ├── web.py · cli.py                    web app and commands
│   └── static/                            the page, incl. the 3D scene
├── training/       write questions, train, compare, shrink, measure
├── results/        every run as JSON, plus the tables
├── model_cards/    texts of the Hugging Face pages
└── tests/
```

## 🚀 Quick start

You need [uv](https://docs.astral.sh/uv/) and about 3 GB of disk space.

```bash
git clone https://github.com/UtkarshMidha/stichtag.git
cd stichtag
uv sync
uv run --with huggingface_hub hf download UtkarshMidha/stichtag-app --local-dir data/models   # 1.2 GB
uv run stichtag fetch     # about 800 MB from EUR-Lex, German and English
uv run stichtag build
uv run stichtag serve     # http://127.0.0.1:8000
```

Or without the page:

```bash
uv run stichtag search "Bis wann dürfen Medizinprodukte mit alter Bescheinigung noch verkauft werden?" --on 2022-05-19 --act MDR
uv run stichtag history MDR 120 3
```

Without the models, `stichtag search` falls back to keyword search.

## 🧪 Testing

```bash
uv run pytest             # 19 passed
```

## 🚧 Known limits

- **Five laws only:** GDPR (DSGVO), Medical Devices (MDR), Food Information (LMIV), REACH and Capital Requirements (CRR). Articles only, no annexes or recitals.
- **The date means "in the text", not "applicable".** The MDR has been in the text since 2017, but mostly applies from 26 May 2021.
- **The search runs on the German texts.** English questions work, but were neither trained nor measured.
- **It always returns something**, even when no paragraph answers the question.
- **It does miss.** "Wer darf meine Daten löschen lassen?" ranks a medical device rule above the GDPR right to erasure.
- **Food law starts on 6 December 2013**, because EUR-Lex has no German web text of the first version. 12 paragraph versions have no usable English text and are shown in German.
- **Made for one person on one computer.** There is no login or rate limit, so do not put it on the internet as it is.
- Consolidated texts are documentation, only the Official Journal is authentic. **Not legal advice.**

## 📜 Sources

Law texts: EUR-Lex, © European Union, CC BY 4.0, split into paragraphs and with change marks removed.
Base models: [multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large) (MIT) and
[bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) (Apache-2.0).
Bundled with the page: [Motion](https://motion.dev) and [three.js](https://threejs.org) (MIT), Archivo and Source Serif 4 (OFL).

## 📄 License and citation

[Apache 2.0](LICENSE). You may use, change and share the code, also commercially. If you share it or something
built on it, you must keep the [NOTICE](NOTICE) with my name. If you use Stichtag, its models or its results, please cite:

```bibtex
@software{midha2026stichtag,
  author = {Midha, Utkarsh},
  title  = {Stichtag: search EU law as it stood on any day},
  year   = {2026},
  url    = {https://github.com/UtkarshMidha/stichtag}
}
```
