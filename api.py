"""FastAPI backend for the local RAG assistant.

Wraps the RAGEngine (rag.py) in a small HTTP API and serves the custom
single-page frontend in ./web.

Run with:  python -m uvicorn api:app --port 8000
"""

import json
import time
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from rag import RAGEngine, EMBED_MODEL, SUPPORTED_EXTS

BASE = Path(__file__).parent
DATA_DIR = BASE / "data"
DATA_DIR.mkdir(exist_ok=True)

engine = RAGEngine(persist_dir=str(BASE / "chroma_db"))
app = FastAPI(title="Chat With Your Docs")


class ChatIn(BaseModel):
    question: str
    k: int = 3
    model: str | None = None


def _docs_payload() -> dict:
    docs = engine.list_documents()
    return {"documents": docs, "total_chunks": sum(docs.values()), "doc_count": len(docs)}


@app.get("/api/status")
def status():
    ok, msg = engine.check_ollama()
    return {
        "ollama": ok,
        "status": msg,
        "models": engine.available_models(),
        "embed_model": EMBED_MODEL,
        "supported_types": sorted(e.lstrip(".") for e in SUPPORTED_EXTS),
        **_docs_payload(),
    }


@app.post("/api/upload")
async def upload(files: list[UploadFile] = File(...)):
    ingested = {}
    for f in files:
        dest = DATA_DIR / Path(f.filename).name
        dest.write_bytes(await f.read())
        ingested[dest.name] = engine.ingest_file(dest)
    return {"ingested": ingested, **_docs_payload()}


@app.post("/api/ingest-samples")
def ingest_samples():
    indexed = engine.list_documents()
    added = {}
    for p in DATA_DIR.glob("*"):
        if p.suffix.lower() in SUPPORTED_EXTS and p.name not in indexed:
            added[p.name] = engine.ingest_file(p)
    return {"ingested": added, **_docs_payload()}


@app.delete("/api/documents/{source}")
def delete_document(source: str):
    engine.delete_document(source)
    return _docs_payload()


@app.post("/api/clear")
def clear():
    engine.clear()
    return _docs_payload()


@app.post("/api/chat")
def chat(payload: ChatIn):
    chunks = engine.retrieve(payload.question, k=payload.k)

    def generate():
        # 1) sources first
        yield json.dumps({
            "type": "sources",
            "data": [
                {"source": c["source"], "chunk": c["chunk"], "text": c["text"][:500]}
                for c in chunks
            ],
        }) + "\n"
        # 2) stream the answer tokens
        start, first = time.perf_counter(), None
        for tok in engine.stream_answer(payload.question, chunks, model=payload.model):
            if first is None:
                first = time.perf_counter() - start
            yield json.dumps({"type": "token", "text": tok}) + "\n"
        # 3) closing stats
        yield json.dumps({
            "type": "done",
            "total": round(time.perf_counter() - start, 1),
            "first": round(first or 0, 1),
            "model": payload.model or "",
        }) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


# Serve the frontend (must be mounted last, after the /api routes).
app.mount("/", StaticFiles(directory=str(BASE / "web"), html=True), name="web")
