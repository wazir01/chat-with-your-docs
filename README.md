# 📄 Chat With Your Docs — Local RAG Assistant

Upload your PDFs / notes and ask questions about them. Answers are grounded in
**your** documents and cite their sources. Everything runs **100% locally** —
no API keys, no cloud, no cost — using [Ollama](https://ollama.com) for the LLM
and embeddings and [ChromaDB](https://www.trychroma.com) as the vector store.

This is Project #1 of 4 in the LLM / RAG learning track.

## How it works (the RAG loop)

```
          ┌─────────┐   ┌──────────┐   ┌─────────────┐
 docs ──▶ │  chunk  │─▶ │  embed   │─▶ │  ChromaDB   │   (indexing, once)
          └─────────┘   └──────────┘   └─────────────┘
                                              │
 question ──▶ embed ──▶ similarity search ────┘
                 │
                 ▼
     top-k relevant chunks  ──▶  LLM (with the chunks as context)  ──▶  answer + citations
```

## Prerequisites

### 1. Python 3.10+
Python is **not currently installed** on this machine. Install it first:

- Download from <https://www.python.org/downloads/> and run the installer.
- **Important:** on the first screen, tick **"Add python.exe to PATH"**.
- Verify in a new terminal: `python --version`

### 2. Ollama (the local LLM runtime)
- Download and install from <https://ollama.com/download>.
- After installing, pull the two models this app uses:

```powershell
ollama pull llama3.2          # chat model (~2 GB)
ollama pull nomic-embed-text  # embedding model (~275 MB)
```

Ollama runs a background server at `http://localhost:11434` automatically.

> Low on RAM/disk? Use a smaller chat model: `ollama pull llama3.2:1b`,
> then set `CHAT_MODEL=llama3.2:1b` (copy `.env.example` to `.env`).

## Setup

From this folder (`01-chat-with-your-docs`):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # Windows PowerShell
pip install -r requirements.txt
```

> If activation is blocked by execution policy, run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Run

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --port 8000
```

Then open **<http://localhost:8000>** in your browser. Or just double-click
**`run.bat`**, which starts the server and opens the page for you.

> **Two front ends:** the primary UI is a **custom HTML/CSS/JS app** served by a
> **FastAPI** backend (`api.py` + `web/`). An older **Streamlit** version
> (`app.py`) is kept for reference — run it with `python -m streamlit run app.py`.
>
> **Why `.\.venv\Scripts\python.exe` and not `python`?** On this machine bare
> `python` hits a Microsoft Store stub and console-script `.exe` shims are blocked
> by Smart App Control. Going through the venv's `python.exe` avoids both.

1. In the sidebar, upload a PDF/TXT/MD file (or use the included `data/sample.md`).
2. Click **Ingest uploaded files**.
3. Ask a question in the chat box.

### Try it with the sample
The repo ships a fake company handbook at `data/sample.md`. Ingest it from the
command line and start asking:

```powershell
python ingest.py                 # indexes everything in ./data
python -m streamlit run app.py
```

Then ask things like:
- *"How many vacation days do full-time employees get?"*
- *"What's the rule for expenses over $100?"*
- *"Can I work remotely full time?"*
- *"What's the capital of France?"*  → it should refuse (not in the docs).

## Project layout

| File | What it does |
|------|--------------|
| `rag.py` | Core RAG engine: chunk, embed, store, retrieve, generate |
| `api.py` | **FastAPI backend** — REST + streaming chat, serves the frontend |
| `web/` | **Custom frontend** — `index.html`, `style.css`, `app.js` |
| `app.py` | Older Streamlit UI (optional/reference) |
| `ingest.py` | CLI to bulk-ingest files from `./data` |
| `data/` | Your source documents live here |
| `chroma_db/` | The local vector database (auto-created, git-ignored) |

### Architecture
```
Browser (web/)  ──HTTP/JSON──▶  FastAPI (api.py)  ──▶  RAGEngine (rag.py)  ──▶  Ollama + ChromaDB
     ▲                                                                              │
     └──────────────  streamed answer tokens (NDJSON)  ◀───────────────────────────┘
```

## Ideas to extend it (great for your resume)
- **Hybrid search** — combine keyword (BM25) + vector search for better recall.
- **Reranking** — re-score retrieved chunks with a cross-encoder before answering.
- **Evaluation** — add a small test set and measure answer faithfulness/relevance.
  *(This is exactly what Project #4 builds on top of this one.)*
- **Smarter chunking** — split on headings/sentences instead of fixed characters.
- **Show confidence** — surface the similarity distance so users gauge trust.

## Troubleshooting
- **`httpx.ConnectError` / connection refused** → Ollama isn't running. Open the
  Ollama app, or run `ollama serve`, and confirm `ollama list` shows your models.
- **First question is slow** → the model loads into memory on first use; later
  questions are faster.
- **"I don't know based on the provided documents."** → the answer wasn't found
  in your indexed text. Add more documents or raise `k` in the sidebar.
