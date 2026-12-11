// ───────────── helpers ─────────────
const $ = (id) => document.getElementById(id);
const chat = $("chat");
let state = { model: null, k: 3, busy: false };

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function renderMarkdown(s) {
  let h = escapeHtml(s);
  h = h.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  h = h.replace(/`([^`]+)`/g, "<code>$1</code>");
  h = h.replace(/\[Source (\d+)\]/g, '<span class="cite">[Source $1]</span>');
  const paras = h.split(/\n\n+/).map((p) => `<p>${p.replace(/\n/g, "<br>")}</p>`).join("");
  return paras;
}
function toast(msg) {
  let t = $("toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; t.className = "toast"; document.body.appendChild(t); }
  t.textContent = msg; t.classList.add("show");
  clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove("show"), 2200);
}
function scrollDown() { chat.scrollTop = chat.scrollHeight; }
function animateCount(el, target) {
  const start = parseInt(el.textContent) || 0;
  if (start === target) return;
  const dur = 550, t0 = performance.now();
  (function step(now) {
    const p = Math.min(1, (now - t0) / dur);
    el.textContent = Math.round(start + (target - start) * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(step);
  })(performance.now());
}

// ───────────── status / documents ─────────────
async function refreshStatus() {
  try {
    const s = await (await fetch("/api/status")).json();
    // status pill
    $("statusDot").className = "dot " + (s.ollama ? "online" : "offline");
    $("statusText").textContent = s.ollama ? "Ollama online" : "Ollama offline";
    // metrics (animated count-up)
    animateCount($("statDocs"), s.doc_count);
    animateCount($("statChunks"), s.total_chunks);
    // supported types hint
    $("dzTypes").textContent = `${s.supported_types.length} types · PDF, DOCX, PPTX, HTML, CSV, code…`;
    // models
    const sel = $("modelSelect");
    if (sel.options.length === 0 && s.models.length) {
      s.models.forEach((m) => { const o = document.createElement("option"); o.value = m; o.textContent = m; sel.appendChild(o); });
      const pref = s.models.find((m) => m.includes("llama3.2:1b")) || s.models[0];
      sel.value = pref; state.model = pref; $("modelChip").textContent = pref;
    }
    renderDocs(s.documents);
    $("ingestSamplesBtn").hidden = s.doc_count > 0 ? false : s.total_chunks > 0;
  } catch (e) {
    $("statusDot").className = "dot offline"; $("statusText").textContent = "Server unreachable";
  }
}
function renderDocs(documents) {
  const list = $("docList");
  const entries = Object.entries(documents);
  if (!entries.length) { list.innerHTML = '<div class="doc-empty">No documents yet</div>'; return; }
  const max = Math.max(...entries.map(([, c]) => c));
  list.innerHTML = entries.map(([name, cnt]) => `
    <div class="doc-item">
      <span class="doc-ic">📄</span>
      <div class="doc-meta">
        <div class="doc-name" title="${escapeHtml(name)}">${escapeHtml(name)}</div>
        <div class="doc-cnt">${cnt} chunks</div>
        <div class="doc-bar" style="width:${Math.max(12, (cnt / max) * 100)}%"></div>
      </div>
      <button class="doc-del" data-doc="${escapeHtml(name)}" title="Remove">🗑</button>
    </div>`).join("");
  list.querySelectorAll(".doc-del").forEach((b) => b.onclick = () => deleteDoc(b.dataset.doc));
}
async function deleteDoc(name) {
  await fetch(`/api/documents/${encodeURIComponent(name)}`, { method: "DELETE" });
  toast(`Removed ${name}`); refreshStatus();
}

// ───────────── uploads ─────────────
async function uploadFiles(fileList) {
  const files = [...fileList];
  if (!files.length) return;
  const fd = new FormData();
  files.forEach((f) => fd.append("files", f));
  toast(`Ingesting ${files.length} file(s)…`);
  try {
    const r = await (await fetch("/api/upload", { method: "POST", body: fd })).json();
    const total = Object.values(r.ingested).reduce((a, b) => a + b, 0);
    toast(`Added ${total} chunks from ${files.length} file(s)`);
    refreshStatus();
  } catch (e) { toast("Upload failed"); }
}

// ───────────── chat ─────────────
function addMessage(role) {
  $("emptyState")?.remove();
  const msg = document.createElement("div");
  msg.className = `msg ${role}`;
  msg.innerHTML = `<div class="avatar">${role === "user" ? "🧑" : "🤖"}</div><div class="bubble"></div>`;
  chat.appendChild(msg);
  scrollDown();
  return msg.querySelector(".bubble");
}

async function sendQuestion(text) {
  if (state.busy || !text.trim()) return;
  state.busy = true; $("sendBtn").disabled = true;

  const userBubble = addMessage("user");
  userBubble.innerHTML = renderMarkdown(text);

  const bubble = addMessage("bot");
  bubble.innerHTML = '<span class="cursor"></span>';

  let answer = "", sources = [];
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: text, k: state.k, model: state.model }),
    });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        if (!line.trim()) continue;
        const evt = JSON.parse(line);
        if (evt.type === "sources") sources = evt.data;
        else if (evt.type === "token") {
          answer += evt.text;
          bubble.innerHTML = renderMarkdown(answer) + '<span class="cursor"></span>';
          scrollDown();
        } else if (evt.type === "done") {
          bubble.innerHTML = renderMarkdown(answer) + metaHtml(evt) + sourcesHtml(sources);
          scrollDown();
        }
      }
    }
  } catch (e) {
    bubble.innerHTML = renderMarkdown("⚠️ Something went wrong reaching the model. Is Ollama running?");
  } finally {
    state.busy = false; $("sendBtn").disabled = false;
  }
}
function metaHtml(d) {
  return `<div class="meta"><span class="spark">⚡</span> ${d.total}s total · ${d.first}s to first token · ${escapeHtml(d.model)}</div>`;
}
function sourcesHtml(sources) {
  if (!sources.length) return "";
  const items = sources.map((s, i) => `
    <div class="src"><div class="src-h">[Source ${i + 1}] ${escapeHtml(s.source)} · chunk ${s.chunk}</div>
    <div class="src-t">${escapeHtml(s.text.slice(0, 300))}${s.text.length > 300 ? "…" : ""}</div></div>`).join("");
  return `<details class="sources"><summary>📎 ${sources.length} sources</summary>${items}</details>`;
}

// ───────────── wire up ─────────────
function autosize(el) { el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 160) + "px"; }

window.addEventListener("DOMContentLoaded", () => {
  refreshStatus();
  setInterval(refreshStatus, 15000); // keep status pill live

  const input = $("input");
  input.addEventListener("input", () => autosize(input));
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); const t = input.value; input.value = ""; autosize(input); sendQuestion(t); }
  });
  $("sendBtn").onclick = () => { const t = input.value; input.value = ""; autosize(input); sendQuestion(t); };

  document.querySelectorAll(".chip").forEach((c) => c.onclick = () => sendQuestion(c.textContent));

  // model + k
  $("modelSelect").onchange = (e) => { state.model = e.target.value; $("modelChip").textContent = e.target.value; };
  $("kSlider").oninput = (e) => { state.k = +e.target.value; $("kValue").textContent = e.target.value; };

  // upload: click + drag-drop
  const dz = $("dropzone"), fi = $("fileInput");
  fi.onchange = () => { uploadFiles(fi.files); fi.value = ""; };
  ["dragover", "dragenter"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("drag"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("drag"); }));
  dz.addEventListener("drop", (e) => uploadFiles(e.dataTransfer.files));

  $("ingestSamplesBtn").onclick = async () => { toast("Ingesting samples…"); await fetch("/api/ingest-samples", { method: "POST" }); refreshStatus(); };
  $("clearBtn").onclick = async () => {
    if (!confirm("Remove all indexed documents?")) return;
    await fetch("/api/clear", { method: "POST" });
    chat.querySelectorAll(".msg").forEach((m) => m.remove());
    toast("Index cleared"); refreshStatus();
  };
});
