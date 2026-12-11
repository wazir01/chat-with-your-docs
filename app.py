"""Streamlit chat UI + dynamic dashboard for the local RAG assistant.

Run with:  python -m streamlit run app.py
"""

import time
from pathlib import Path

import streamlit as st

from rag import RAGEngine, CHAT_MODEL, EMBED_MODEL, SUPPORTED_EXTS

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
SUPPORTED = SUPPORTED_EXTS
UPLOAD_TYPES = sorted(e.lstrip(".") for e in SUPPORTED_EXTS)

st.set_page_config(page_title="Chat With Your Docs", page_icon="📄", layout="wide")

# ─────────────────────────── Styling ───────────────────────────
st.markdown(
    """
    <style>
      .block-container { padding-top: 2.2rem; }
      /* Gradient hero title */
      .hero h1 {
          font-size: 2.4rem; font-weight: 800; margin-bottom: .1rem;
          background: linear-gradient(90deg,#6c8cff,#a66cff 60%,#ff8fcf);
          -webkit-background-clip: text; -webkit-text-fill-color: transparent;
      }
      .hero p { color:#9aa0ad; margin-top:0; }
      /* Metric cards */
      div[data-testid="stMetric"] {
          background: #161a23; border: 1px solid #262b36;
          padding: 14px 18px; border-radius: 14px;
      }
      div[data-testid="stMetric"]:hover { border-color:#6c8cff; }
      div[data-testid="stMetricValue"] { font-size: 1.5rem; }
      /* Chat bubbles */
      div[data-testid="stChatMessage"] {
          background:#161a23; border:1px solid #232834; border-radius:14px;
      }
      /* Buttons */
      .stButton button { border-radius: 10px; border:1px solid #2a2f3a; }
      .stButton button:hover { border-color:#6c8cff; color:#fff; }
      /* Example chips */
      .example-hint { color:#9aa0ad; font-size:.95rem; margin:.4rem 0 .2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_engine() -> RAGEngine:
    return RAGEngine()


engine = get_engine()

if "messages" not in st.session_state:
    st.session_state.messages = []


def render_sources(chunks: list[dict]) -> None:
    with st.expander(f"📎 Sources ({len(chunks)})"):
        for i, s in enumerate(chunks, 1):
            st.markdown(f"**[Source {i}] {s['source']}** · chunk {s['chunk']}")
            preview = s["text"][:400]
            st.caption(preview + ("…" if len(s["text"]) > 400 else ""))


# ─────────────────────────── Sidebar ───────────────────────────
with st.sidebar:
    st.header("📁 Documents")

    uploads = st.file_uploader(
        "Upload documents",
        type=UPLOAD_TYPES,
        accept_multiple_files=True,
        help="PDF, Word, PowerPoint, HTML, and many text/data/code formats.",
    )
    st.caption(f"Supports {len(UPLOAD_TYPES)} types — PDF, DOCX, PPTX, HTML, CSV, JSON, code & more.")

    if st.button("⬆️ Ingest uploaded files", use_container_width=True, type="primary"):
        if not uploads:
            st.warning("Choose one or more files first.")
        else:
            bar = st.progress(0.0, text="Ingesting…")
            for idx, f in enumerate(uploads):
                dest = DATA_DIR / f.name
                dest.write_bytes(f.getbuffer())
                n = engine.ingest_file(dest)
                bar.progress((idx + 1) / len(uploads), text=f"✅ {f.name}: {n} chunks")
            st.success("Ingestion complete.")
            st.rerun()

    on_disk = [p for p in DATA_DIR.glob("*") if p.suffix.lower() in SUPPORTED]
    indexed = engine.list_documents()
    not_indexed = [p for p in on_disk if p.name not in indexed]
    if not_indexed:
        if st.button(f"📥 Ingest {len(not_indexed)} file(s) from ./data", use_container_width=True):
            bar = st.progress(0.0, text="Ingesting…")
            for idx, p in enumerate(not_indexed):
                n = engine.ingest_file(p)
                bar.progress((idx + 1) / len(not_indexed), text=f"✅ {p.name}: {n} chunks")
            st.rerun()

    st.divider()
    st.subheader("📚 Indexed")
    if not indexed:
        st.caption("Nothing indexed yet.")
    else:
        for src, cnt in indexed.items():
            c1, c2 = st.columns([0.82, 0.18])
            c1.caption(f"📄 **{src}** · {cnt} chunks")
            if c2.button("🗑", key=f"del_{src}", help=f"Remove {src}"):
                engine.delete_document(src)
                st.rerun()

    st.divider()
    st.subheader("⚙️ Settings")
    models = engine.available_models()
    if models:
        # Prefer the fast 1B model as default if present.
        pref = next((m for m in models if "llama3.2:1b" in m), models[0])
        chat_model = st.selectbox("Chat model", models, index=models.index(pref),
                                  help="Smaller models (1b) answer faster on CPU.")
        st.caption("⚡ `1b` = fastest · 🎯 `3b` = more accurate (slower on CPU)")
    else:
        chat_model = CHAT_MODEL
        st.caption("No models found — is Ollama running?")
    top_k = st.slider("Chunks to retrieve (k)", 1, 10, 3,
                      help="Fewer chunks = faster answers.")

    if st.button("🧹 Clear entire index", use_container_width=True):
        engine.clear()
        st.session_state.messages = []
        st.rerun()

# ─────────────────────────── Header + live dashboard ───────────────────────────
ok, status_msg = engine.check_ollama()
docs = engine.list_documents()
total_chunks = sum(docs.values())
avg_chunks = round(total_chunks / len(docs), 1) if docs else 0

st.markdown(
    "<div class='hero'><h1>📄 Chat With Your Docs</h1>"
    f"<p>Local RAG · chat <code>{chat_model}</code> · embeddings <code>{EMBED_MODEL}</code> · via Ollama</p></div>",
    unsafe_allow_html=True,
)

m1, m2, m3, m4 = st.columns(4)
m1.metric("📚 Documents", len(docs))
m2.metric("🧩 Chunks", total_chunks)
m3.metric("📊 Avg chunks / doc", avg_chunks)
m4.metric("🤖 Ollama", "🟢 Online" if ok else "🔴 Offline", help=status_msg)

if not ok:
    st.error(f"Ollama problem: {status_msg} — open the Ollama app, then refresh.")

with st.expander("📊 Index overview", expanded=bool(docs)):
    if docs:
        st.caption("Chunks per document")
        max_cnt = max(docs.values())
        for src, cnt in docs.items():
            st.progress(cnt / max_cnt, text=f"📄 {src} — {cnt} chunks")
    else:
        st.info("No documents indexed yet. Upload files or ingest the samples from the sidebar.")

st.divider()

# ─────────────────────────── Chat ───────────────────────────
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("meta"):
            st.caption(m["meta"])
        if m.get("sources"):
            render_sources(m["sources"])

# Example-question chips (only before the first question)
pending = None
if not st.session_state.messages:
    st.markdown("<div class='example-hint'>💡 Try one of these:</div>", unsafe_allow_html=True)
    examples = [
        "How many vacation days do employees get?",
        "Do I need approval for a $250 expense?",
        "What's the warranty on the Acme R1?",
        "How do I connect to the VPN?",
    ]
    cols = st.columns(2)
    for i, ex in enumerate(examples):
        if cols[i % 2].button(ex, key=f"ex_{i}", use_container_width=True):
            pending = ex

prompt = st.chat_input("Ask a question about your documents...") or pending

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        if total_chunks == 0:
            msg = "No documents indexed yet. Add files in the sidebar first."
            st.warning(msg)
            st.session_state.messages.append({"role": "assistant", "content": msg})
        elif not ok:
            msg = f"Can't reach Ollama ({status_msg}). Start the Ollama app and try again."
            st.warning(msg)
            st.session_state.messages.append({"role": "assistant", "content": msg})
        else:
            chunks = engine.retrieve(prompt, k=top_k)
            placeholder = st.empty()
            placeholder.markdown("_Thinking…_ ▌")
            answer, start, first = "", time.perf_counter(), None
            for token in engine.stream_answer(prompt, chunks, model=chat_model):
                if first is None:
                    first = time.perf_counter() - start
                answer += token
                placeholder.markdown(answer + "▌")
            placeholder.markdown(answer)
            elapsed = time.perf_counter() - start
            meta = f"⚡ {elapsed:.1f}s total · {first:.1f}s to first token · {chat_model}"
            st.caption(meta)
            render_sources(chunks)
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "meta": meta, "sources": chunks}
            )
    if pending:  # a chip was clicked — rerun so the input box resets cleanly
        st.rerun()
