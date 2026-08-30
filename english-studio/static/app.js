/* English Studio front-end */
"use strict";

const $ = (id) => document.getElementById(id);
let tree = { notebooks: [] };
let currentNote = null;      // full note object
let currentView = "reader";  // reader | vocab | import
let selText = "", selContext = "";
let audioEl = new Audio();

const md = (text) => DOMPurify.sanitize(marked.parse(text || ""));

function toast(msg, ms = 2200) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.remove("show"), ms);
}

async function api(path, opts = {}) {
  if (opts.json) {
    opts.body = JSON.stringify(opts.json);
    opts.headers = { "Content-Type": "application/json" };
    delete opts.json;
  }
  const r = await fetch(path, opts);
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = (await r.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return r.json();
}

/* ---------------- tree / navigation ---------------- */

async function loadTree() {
  tree = await api("/api/tree");
  const el = $("tree");
  el.innerHTML = "";
  for (const nb of tree.notebooks) {
    const nbDiv = document.createElement("div");
    nbDiv.className = "nb";
    const head = document.createElement("div");
    head.className = "nb-head";
    head.innerHTML = `<span>${nb.emoji}</span><span>${esc(nb.name)}</span><span class="count">${nb.notes.length}</span>`;
    head.oncontextmenu = (e) => { e.preventDefault(); notebookMenu(nb); };
    head.onclick = () => { nbDiv.querySelector(".nb-notes").classList.toggle("hide"); };
    nbDiv.appendChild(head);
    const list = document.createElement("div");
    list.className = "nb-notes";
    for (const n of nb.notes) {
      const item = document.createElement("div");
      item.className = "note-item" + (currentNote && currentNote.id === n.id ? " active" : "");
      item.dataset.noteId = n.id;
      item.textContent = n.title;
      item.onclick = () => openNote(n.id);
      list.appendChild(item);
    }
    nbDiv.appendChild(list);
    el.appendChild(nbDiv);
  }
  // import notebook selector
  const sel = $("import-nb");
  sel.innerHTML = tree.notebooks.map(nb => `<option value="${nb.id}">${nb.emoji} ${esc(nb.name)}</option>`).join("");
  refreshVocabCount();
}

function esc(s) { return (s || "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

function notebookMenu(nb) {
  if (confirm(`删除笔记本「${nb.name}」及其全部笔记？`)) {
    api(`/api/notebooks/${nb.id}`, { method: "DELETE" }).then(loadTree);
  }
}

async function newNotebook() {
  const name = prompt("笔记本名称：");
  if (!name) return;
  await api("/api/notebooks", { method: "POST", json: { name } });
  loadTree();
}

async function newNoteInCurrent() {
  let nbId = currentNote ? currentNote.notebook_id : (tree.notebooks[0] && tree.notebooks[0].id);
  if (!nbId) { toast("请先创建一个笔记本"); return; }
  const r = await api("/api/notes", { method: "POST", json: { notebook_id: nbId, title: "未命名笔记" } });
  await loadTree();
  openNote(r.id);
  toggleEdit(true);
}

async function openNote(id) {
  currentNote = await api(`/api/notes/${id}`);
  showView("reader");
  $("note-title-input").value = currentNote.title;
  $("reader").innerHTML = md(currentNote.content_md) || '<div class="empty-hint">（空笔记 — 点右上「✏️ 编辑」开始写）</div>';
  $("editor").value = currentNote.content_md;
  $("editor-wrap").style.display = "none";
  $("reader").style.display = "block";
  renderAIMsgs();
  document.querySelectorAll(".note-item").forEach(el =>
    el.classList.toggle("active", +el.dataset.noteId === id));
  $("content-scroll").scrollTop = 0;
}

function showView(v) {
  currentView = v;
  $("reader").style.display = v === "reader" ? "block" : "none";
  $("editor-wrap").style.display = "none";
  $("view-vocab").style.display = v === "vocab" ? "block" : "none";
  $("view-import").style.display = v === "import" ? "block" : "none";
  $("nav-vocab").classList.toggle("active", v === "vocab");
  $("nav-import").classList.toggle("active", v === "import");
  document.querySelector("#topbar").style.visibility = v === "reader" ? "visible" : "hidden";
  if (v === "vocab") loadVocab();
}

/* ---------------- note editing ---------------- */

function toggleEdit(force) {
  if (!currentNote) { toast("请先打开一篇笔记"); return; }
  const editing = $("editor-wrap").style.display === "block";
  const on = force === true ? true : !editing;
  $("editor-wrap").style.display = on ? "block" : "none";
  $("reader").style.display = on ? "none" : "block";
  if (on) $("editor").focus();
}

async function saveEditor() {
  if (!currentNote) return;
  const content = $("editor").value;
  await api(`/api/notes/${currentNote.id}`, { method: "PATCH", json: { content_md: content } });
  currentNote.content_md = content;
  $("reader").innerHTML = md(content);
  toggleEdit();
  toast("已保存");
}

async function saveTitle() {
  if (!currentNote) return;
  const title = $("note-title-input").value.trim() || "未命名笔记";
  await api(`/api/notes/${currentNote.id}`, { method: "PATCH", json: { title } });
  currentNote.title = title;
  loadTree();
}

async function deleteCurrentNote() {
  if (!currentNote) return;
  if (!confirm(`删除笔记《${currentNote.title}》？`)) return;
  await api(`/api/notes/${currentNote.id}`, { method: "DELETE" });
  currentNote = null;
  $("note-title-input").value = "";
  $("reader").innerHTML = '<div class="empty-hint">笔记已删除</div>';
  loadTree();
}

/* ---------------- selection popup ---------------- */

const pop = $("sel-pop"), transBox = $("sel-trans");

document.addEventListener("selectionchange", () => {
  const s = window.getSelection();
  if (!s || s.isCollapsed) { hidePop(); }
});

$("content-scroll").addEventListener("mouseup", () => {
  setTimeout(() => {
    const s = window.getSelection();
    if (!s || s.isCollapsed) return;
    const text = s.toString().trim();
    if (!text || text.length > 800) return;
    // only inside reader / vocab views
    const anchor = s.anchorNode && s.anchorNode.parentElement;
    if (!anchor || !anchor.closest("#reader, #view-vocab")) return;
    selText = text;
    // sentence context
    const full = anchor.closest("p, li, td, blockquote, h1, h2, h3");
    selContext = full ? full.textContent.trim().slice(0, 300) : "";
    const rect = s.getRangeAt(0).getBoundingClientRect();
    pop.classList.add("show");
    const top = Math.max(8, rect.top - pop.offsetHeight - 8);
    let left = rect.left + rect.width / 2 - pop.offsetWidth / 2;
    left = Math.max(8, Math.min(left, window.innerWidth - pop.offsetWidth - 8));
    pop.style.top = top + "px";
    pop.style.left = left + "px";
    pop._rect = rect;
  }, 10);
});

function hidePop() { pop.classList.remove("show"); transBox.classList.remove("show"); }
document.addEventListener("mousedown", (e) => {
  if (!pop.contains(e.target) && !transBox.contains(e.target)) hidePop();
});

function popSpeak() { speak(selText); }

function speak(text) {
  if (!text) return;
  // Prefer Google TTS via server proxy; fall back to browser speechSynthesis
  audioEl.pause();
  audioEl = new Audio(`/api/tts?text=${encodeURIComponent(text.slice(0, 200))}&tl=en`);
  audioEl.play().catch(() => {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "en-US"; u.rate = 0.95;
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  });
}

async function popTranslate() {
  if (!selText) return;
  transBox.innerHTML = '<span class="thinking">翻译中…</span>';
  positionTransBox();
  transBox.classList.add("show");
  try {
    const r = await api(`/api/translate?text=${encodeURIComponent(selText)}&tl=zh-CN`);
    let html = `<div class="tr-main">${esc(r.translated)}</div>`;
    if (r.dictionary && r.dictionary.length) {
      html += r.dictionary.map(d => `<div class="tr-dict"><b>${esc(d.pos)}</b> ${d.terms.map(esc).join("，")}</div>`).join("");
    }
    html += `<div style="margin-top:8px"><button class="ghost" onclick="speak(selText)">🔊 再听一遍</button></div>`;
    transBox.innerHTML = html;
    positionTransBox();
  } catch (e) {
    transBox.innerHTML = `<span class="thinking">翻译失败：${esc(e.message)}</span>`;
  }
  speak(selText); // 主要需求：听发音
}

function positionTransBox() {
  const rect = pop._rect || { bottom: 100, left: 100, width: 0 };
  transBox.style.top = Math.min(rect.bottom + 10, window.innerHeight - 180) + "px";
  transBox.style.left = Math.max(8, Math.min(rect.left, window.innerWidth - 400)) + "px";
}

async function popAddVocab() {
  if (!selText) return;
  try {
    const r = await api("/api/vocab", {
      method: "POST",
      json: { word: selText, context: selContext, note_id: currentNote ? currentNote.id : null },
    });
    toast(`已加入生词本：${selText}${r.translation ? " → " + r.translation : ""}`);
    refreshVocabCount();
  } catch (e) { toast("添加失败：" + e.message); }
  hidePop();
}

function popAskAI() {
  if (!selText) return;
  openAI();
  $("ai-input").value = `讲解这段：「${selText.slice(0, 120)}」`;
  $("ai-input").dataset.selection = selText;
  $("ai-input").focus();
  hidePop();
}

/* ---------------- AI drawer ---------------- */

function toggleAI() { $("ai-drawer").classList.toggle("open"); }
function openAI() { $("ai-drawer").classList.add("open"); }

function renderAIMsgs() {
  const box = $("ai-msgs");
  box.innerHTML = "";
  const msgs = (currentNote && currentNote.ai_messages) || [];
  if (!msgs.length) {
    box.innerHTML = '<div class="thinking">对当前笔记划选文字后点「✨ 问 AI」，或直接在下方提问。</div>';
    return;
  }
  for (const m of msgs) addMsg(m.role, m.content, false);
  box.scrollTop = box.scrollHeight;
}

function addMsg(role, content, scroll = true) {
  const box = $("ai-msgs");
  const div = document.createElement("div");
  div.className = "msg " + role;
  if (role === "assistant") div.innerHTML = md(content);
  else div.textContent = content;
  box.appendChild(div);
  if (scroll) box.scrollTop = box.scrollHeight;
  return div;
}

async function sendAI() {
  const input = $("ai-input");
  const q = input.value.trim();
  if (!q) return;
  const selection = input.dataset.selection || "";
  input.dataset.selection = "";
  input.value = "";
  addMsg("user", q);
  const thinking = addMsg("assistant", "");
  thinking.innerHTML = '<span class="thinking"><span class="spin">⏳</span> AI 思考中…（走你的订阅，稍等）</span>';
  try {
    const r = await api("/api/ai/ask", {
      method: "POST",
      json: { question: q, selection, note_id: currentNote ? currentNote.id : null },
    });
    thinking.innerHTML = md(r.answer);
    if (currentNote) currentNote.ai_messages.push({ role: "user", content: q }, { role: "assistant", content: r.answer });
  } catch (e) {
    thinking.innerHTML = `<span class="thinking">出错：${esc(e.message)}</span>`;
  }
  $("ai-msgs").scrollTop = $("ai-msgs").scrollHeight;
}

$("ai-input").addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") sendAI();
});

/* ---------------- vocab view ---------------- */

async function refreshVocabCount() {
  try {
    const r = await api("/api/vocab");
    $("vocab-count").textContent = r.vocab.length || "";
  } catch {}
}

async function loadVocab() {
  const r = await api("/api/vocab");
  const box = $("vocab-list");
  box.innerHTML = r.vocab.length ? "" : '<div class="empty-hint">生词本还是空的 — 阅读时划选单词，点「＋ 生词」</div>';
  for (const v of r.vocab) {
    const card = document.createElement("div");
    card.className = "vocab-card";
    card.innerHTML = `
      <div class="vocab-top">
        <span class="vocab-word">${esc(v.word)}</span>
        <button class="ghost" onclick="speak(${JSON.stringify(v.word)})">🔊</button>
        <span class="vocab-tr">${esc(v.translation)}</span>
        <span class="vocab-actions">
          <button class="ghost" data-act="card">✨ AI 卡片</button>
          <button class="ghost" data-act="del">🗑</button>
        </span>
      </div>
      ${v.context ? `<div class="vocab-ctx">“${esc(v.context)}”</div>` : ""}
      <div class="vocab-body ${v.card_md ? "" : ""}">${md(v.card_md)}</div>`;
    const body = card.querySelector(".vocab-body");
    card.querySelector('[data-act="card"]').onclick = async (e) => {
      const btn = e.target;
      if (v.card_md) { body.classList.toggle("show"); return; }
      btn.textContent = "⏳ 生成中…";
      try {
        const res = await api(`/api/vocab/${v.id}/card`, { method: "POST" });
        v.card_md = res.card_md;
        body.innerHTML = md(v.card_md);
        body.classList.add("show");
        btn.textContent = "✨ AI 卡片";
      } catch (err) { btn.textContent = "✨ AI 卡片"; toast("生成失败：" + err.message); }
    };
    card.querySelector('[data-act="del"]').onclick = async () => {
      await api(`/api/vocab/${v.id}`, { method: "DELETE" });
      card.remove(); refreshVocabCount();
    };
    if (v.card_md) card.querySelector(".vocab-top").onclick = (e) => {
      if (e.target.tagName !== "BUTTON") body.classList.toggle("show");
    };
    box.appendChild(card);
  }
}

/* ---------------- import ---------------- */

function importTab(t) {
  document.querySelectorAll(".tabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === t));
  $("row-text").style.display = t === "text" ? "flex" : "none";
  $("row-url").style.display = t === "url" ? "flex" : "none";
  $("row-file").style.display = t === "file" ? "flex" : "none";
}

async function doImport() {
  const nbId = +$("import-nb").value;
  if (!nbId) { toast("请先创建笔记本"); return; }
  const organize = $("import-organize").checked;
  const hint = $("import-hint").value.trim();
  const tab = document.querySelector(".tabs button.active").dataset.tab;
  const btn = $("btn-import");
  btn.disabled = true;
  btn.innerHTML = organize ? '<span class="spin">⏳</span> AI 整理中…（可能需要几十秒）' : '<span class="spin">⏳</span> 导入中…';
  try {
    let r;
    if (tab === "text") {
      const text = $("import-text-area").value.trim();
      if (!text) throw new Error("请粘贴文本");
      r = await api("/api/import/text", { method: "POST", json: { notebook_id: nbId, text, organize, hint } });
      $("import-text-area").value = "";
    } else if (tab === "url") {
      const url = $("import-url").value.trim();
      if (!url) throw new Error("请输入 URL");
      r = await api("/api/import/url", { method: "POST", json: { notebook_id: nbId, url, organize, hint } });
    } else {
      const f = $("import-file").files[0];
      if (!f) throw new Error("请选择文件");
      const qs = `notebook_id=${nbId}&organize=${organize}&hint=${encodeURIComponent(hint)}`;
      r = await api(`/api/import/file?${qs}`, {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream", "X-Filename": encodeURIComponent(f.name) },
        body: f,
      });
    }
    if (r.warning) toast("AI 整理失败，已原样保存：" + r.warning, 4000);
    else toast(r.used_ai ? "AI 已整理完成 ✓" : "已导入 ✓");
    await loadTree();
    openNote(r.id);
  } catch (e) {
    toast("导入失败：" + e.message, 4000);
  } finally {
    btn.disabled = false;
    btn.textContent = "开始导入";
  }
}

/* ---------------- settings ---------------- */

async function loadStatus() {
  try {
    const s = await api("/api/status");
    $("provider-sel").value = s.provider;
    const ok = (s.provider === "claude" && s.claude_cli) || (s.provider === "codex" && s.codex_cli) || s.provider === "mock";
    $("provider-dot").textContent = ok ? "🟢" : "🔴";
    $("provider-dot").title = ok ? "CLI 可用" : "找不到对应 CLI，请先安装/登录";
  } catch {}
}

async function saveProvider() {
  await api("/api/settings", { method: "POST", json: { ai_provider: $("provider-sel").value } });
  loadStatus();
}

/* ---------------- init ---------------- */

loadTree().then(() => {
  // auto-open first note
  for (const nb of tree.notebooks) if (nb.notes.length) { openNote(nb.notes[0].id); break; }
});
loadStatus();
