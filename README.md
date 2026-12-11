# 📄 Chat With Your Docs — Local RAG Assistant

> Ask questions about your own documents and get answers **grounded in your files, with citations** — running 100% locally, no API keys, no cloud, no cost.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-local%20LLM-000000?logo=ollama&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector%20store-FF6B6B)
![Status](https://img.shields.io/badge/status-complete-success)

A full **Retrieval-Augmented Generation (RAG)** pipeline: upload documents, and the
assistant retrieves the most relevant passages and uses them as context so the LLM
answers from *your* content — and says "I don't know" when the answer isn't there.
Everything runs on your machine via [Ollama](https://ollama.com) (LLM + embeddings)
and [ChromaDB](https://www.trychroma.com) (vector store).

## 🖼️ Demo

> 📸 *Add a screenshot or GIF of the chat UI here (e.g. `docs/demo.png`) to show it in action.*

## ✨ Features

- **Grounded answers with citations** — every response points back to the source passage.
- **Supports 44 file types** — PDF, DOCX, PPTX, HTML/XML, Markdown, code and plain text.
- **Streaming responses** — answer tokens stream live to the browser over NDJSON.
- **Honest refusals** — if the answer isn't in your documents, it declines instead of hallucinating.
- **Custom web UI** — a hand-built HTML/CSS/JS frontend on a FastAPI backend (not a framework template).
- **100% local & private** — your documents never leave your machine.

## 🧠 How it works (the RAG loop)

```
          ┌─────────┐   ┌──────────┐   ┌─────────────┐
 docs ──▶ │  chunk  │─▶ │  embed   │─▶ │  ChromaDB   │   (indexing, once)
          └─────────┘   └──────────┘   └─────────────┘
                                              │
 question ──▶ embed ──▶ similarity search ────┘
                 │
                 ▼
     top-k relevant chunks ──▶ LLM (chunks as context) ──▶ answer + citations
```

## 🛠️ Tech stack

**Python** · **FastAPI** · **Ollama** (`llama3.2`, `nomic-embed-text`) · **ChromaDB** · vanilla **HTML/CSS/JS**

## 🚀 Quick start

**Prerequisites:** [Python 3.10+](https://www.python.org/downloads/) and [Ollama](https://ollama.com/download).

```bash
# 1. pull the models (once)
ollama pull llama3.2          # chat model  (~2 GB)
ollama pull nomic-embed-text  # embeddings  (~275 MB)

# 2. install
git clone https://github.com/wazir01/chat-with-your-docs.git
cd chat-with-your-docs
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# 3. run
python -m uvicorn api:app --port 8000
```

Then open **http://localhost:8000** (or just double-click **`run.bat`** on Windows).

**Try it:** upload a document (or use the included `data/sample.md`), click **Ingest**, then ask:
*"How many vacation days do full-time employees get?"* — and *"What's the capital of France?"*,
which it should refuse because it isn't in the docs.

## 📁 Project structure

| File | What it does |
|------|--------------|
| `rag.py` | Core RAG engine — chunk, embed, store, retrieve, generate |
| `api.py` | FastAPI backend — REST + streaming chat, serves the frontend |
| `web/` | Custom frontend (`index.html`, `style.css`, `app.js`) |
| `ingest.py` | CLI to bulk-ingest everything in `./data` |
| `data/` | Sample / source documents |
| `app.py` | Older Streamlit UI, kept for reference |

## 📚 Concepts demonstrated

Document chunking · text embeddings · vector similarity search · prompt grounding &
citation · hallucination guarding · streaming LLM output · FastAPI backend design.

## 🔮 Roadmap

- Hybrid search (BM25 + vector) and cross-encoder reranking → *see Project #4 below*
- Heading/sentence-aware chunking
- Surface retrieval confidence scores in the UI

## 🧩 Part of a 4-project local-LLM series

| # | Project | Focus |
|---|---------|-------|
| **1** | **Chat With Your Docs** (this repo) | **RAG over your documents** |
| 2 | [Multi-Tool AI Agent](https://github.com/wazir01/multi-tool-ai-agent) | Tool-calling agent |
| 3 | [AI Code Reviewer](https://github.com/wazir01/ai-code-reviewer) | Structured LLM output |
| 4 | [Evaluated RAG Pipeline](https://github.com/wazir01/evaluated-rag-pipeline) | RAG evaluation |

All four run **100% locally** via Ollama — no API keys, no cloud.
