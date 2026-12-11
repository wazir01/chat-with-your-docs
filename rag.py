"""Core RAG logic: read -> chunk -> embed -> store -> retrieve -> answer.

Everything runs locally through Ollama (chat + embeddings) and ChromaDB
(vector store). No API keys, no cloud calls.
"""

import os
import hashlib
from pathlib import Path

import chromadb
from pypdf import PdfReader
from ollama import Client

# --- Config (override via environment variables or a .env file) ---
CHAT_MODEL = os.getenv("CHAT_MODEL", "llama3.2")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using ONLY the provided context.

Rules:
- Use only the information in the context below. Do not use outside knowledge.
- Cite the sources you used inline, like [Source 1] or [Source 2].
- If the answer is not contained in the context, reply exactly:
  "I don't know based on the provided documents."
- Be concise and accurate."""


# --- Supported file types ---
# Binary/rich formats have dedicated readers; everything in TEXT_EXTS is read as
# UTF-8 text (covers code, config, logs, data files, etc.).
MARKUP_EXTS = {".html", ".htm", ".xml"}
RICH_EXTS = {".pdf", ".docx", ".pptx"}
TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".rst", ".tex", ".log",
    ".csv", ".tsv", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".env",
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".h", ".cpp", ".hpp", ".cs",
    ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".scala", ".sh", ".ps1", ".sql", ".r",
}
SUPPORTED_EXTS = RICH_EXTS | MARKUP_EXTS | TEXT_EXTS


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> list[str]:
    """Split text into overlapping character windows."""
    text = text.strip()
    if not text:
        return []
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + chunk_size])
        start += chunk_size - overlap
    return chunks


def read_file(path) -> str:
    """Extract plain text from any supported file type."""
    path = Path(path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)

    if ext == ".docx":
        from docx import Document  # python-docx
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append("\t".join(cell.text for cell in row.cells))
        return "\n".join(parts)

    if ext == ".pptx":
        from pptx import Presentation  # python-pptx
        prs = Presentation(str(path))
        parts = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    parts.append(shape.text_frame.text)
        return "\n".join(parts)

    if ext in MARKUP_EXTS:
        from bs4 import BeautifulSoup
        html = path.read_text(encoding="utf-8", errors="ignore")
        return BeautifulSoup(html, "html.parser").get_text("\n")

    # Everything else: read as plain UTF-8 text.
    return path.read_text(encoding="utf-8", errors="ignore")


class RAGEngine:
    def __init__(self, persist_dir: str = "chroma_db", collection_name: str = "docs"):
        self.db = chromadb.PersistentClient(path=persist_dir)
        # We pass our own embeddings, so the collection needs no embedding function.
        self.collection = self.db.get_or_create_collection(
            name=collection_name, metadata={"hnsw:space": "cosine"}
        )
        self.ollama = Client(host=OLLAMA_HOST)

    def _embed(self, text: str) -> list[float]:
        return self.ollama.embeddings(
            model=EMBED_MODEL, prompt=text, keep_alive="30m"
        )["embedding"]

    def available_models(self) -> list[str]:
        """Installed Ollama chat models (excludes the embedding model)."""
        try:
            names = [m.get("model", "") for m in self.ollama.list().get("models", [])]
            embed_base = EMBED_MODEL.split(":")[0]
            return [n for n in names if n and embed_base not in n]
        except Exception:
            return []

    def ingest_file(self, path) -> int:
        """Read, chunk, embed, and store one file. Returns the chunk count."""
        chunks = chunk_text(read_file(path))
        if not chunks:
            return 0
        name = Path(path).name
        ids, docs, embs, metas = [], [], [], []
        for i, ch in enumerate(chunks):
            ids.append(hashlib.md5(f"{name}:{i}".encode()).hexdigest())
            docs.append(ch)
            embs.append(self._embed(ch))
            metas.append({"source": name, "chunk": i})
        # upsert => re-ingesting the same file overwrites instead of duplicating
        self.collection.upsert(ids=ids, documents=docs, embeddings=embs, metadatas=metas)
        return len(chunks)

    def count(self) -> int:
        return self.collection.count()

    def list_documents(self) -> dict[str, int]:
        """Return {source_filename: chunk_count} for everything indexed."""
        data = self.collection.get(include=["metadatas"])
        counts: dict[str, int] = {}
        for m in data["metadatas"]:
            src = m.get("source", "?")
            counts[src] = counts.get(src, 0) + 1
        return dict(sorted(counts.items()))

    def delete_document(self, source: str) -> None:
        """Remove every chunk belonging to one source file."""
        self.collection.delete(where={"source": source})

    def check_ollama(self) -> tuple[bool, str]:
        """Check Ollama is reachable and the required models are present."""
        try:
            installed = [m.get("model", "") for m in self.ollama.list().get("models", [])]
            base = {name.split(":")[0] for name in installed}
            missing = [m for m in (CHAT_MODEL, EMBED_MODEL) if m.split(":")[0] not in base]
            if missing:
                return False, "missing model(s): " + ", ".join(missing)
            return True, "connected"
        except Exception as e:  # noqa: BLE001 - surface any connection error to the UI
            return False, str(e)

    def clear(self) -> None:
        name = self.collection.name
        self.db.delete_collection(name)
        self.collection = self.db.get_or_create_collection(
            name=name, metadata={"hnsw:space": "cosine"}
        )

    def retrieve(self, query: str, k: int = 4) -> list[dict]:
        """Return the k most relevant chunks for a query."""
        if self.collection.count() == 0:
            return []
        res = self.collection.query(query_embeddings=[self._embed(query)], n_results=k)
        docs = res["documents"][0]
        metas = res["metadatas"][0]
        dists = res.get("distances", [[None] * len(docs)])[0]
        return [
            {"text": d, "source": m.get("source", "?"), "chunk": m.get("chunk"), "distance": dist}
            for d, m, dist in zip(docs, metas, dists)
        ]

    @staticmethod
    def _build_context(chunks: list[dict]) -> str:
        return "\n\n".join(
            f"[Source {i}: {c['source']}]\n{c['text']}" for i, c in enumerate(chunks, 1)
        )

    def stream_answer(self, query: str, chunks: list[dict], model: str | None = None,
                      num_predict: int = 400):
        """Yield the answer token-by-token, grounded in the retrieved chunks.

        keep_alive keeps the model resident (no slow reloads between questions);
        num_predict caps answer length so it doesn't ramble on slow hardware.
        """
        user_msg = f"Context:\n{self._build_context(chunks)}\n\nQuestion: {query}"
        stream = self.ollama.chat(
            model=model or CHAT_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            stream=True,
            keep_alive="30m",
            options={"num_predict": num_predict, "temperature": 0.2},
        )
        for part in stream:
            yield part["message"]["content"]
