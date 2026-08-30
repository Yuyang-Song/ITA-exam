"""English Studio — personal English-learning note platform.

Run:  uvicorn app.main:app --host 0.0.0.0 --port 8321
"""
import asyncio
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, db, ingest, seed, translate

ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(title="English Studio")
db.init_db()
seed.seed_if_empty()


# ---------------- models ----------------

class NotebookIn(BaseModel):
    name: str
    emoji: str = "📒"

class NoteIn(BaseModel):
    notebook_id: int
    title: str = "未命名笔记"
    content_md: str = ""

class NotePatch(BaseModel):
    title: str | None = None
    content_md: str | None = None
    notebook_id: int | None = None

class ImportText(BaseModel):
    notebook_id: int
    text: str
    title: str = ""
    organize: bool = True
    hint: str = ""

class ImportUrl(BaseModel):
    notebook_id: int
    url: str
    organize: bool = True
    hint: str = ""

class VocabIn(BaseModel):
    word: str
    context: str = ""
    note_id: int | None = None

class AskIn(BaseModel):
    question: str = ""
    selection: str = ""
    note_id: int | None = None
    provider: str | None = None

class SettingsIn(BaseModel):
    ai_provider: str | None = None
    claude_model: str | None = None


# ---------------- notebooks & notes ----------------

@app.get("/api/tree")
def get_tree():
    con = db.connect()
    nbs = db.rows_to_dicts(con.execute(
        "SELECT * FROM notebooks ORDER BY position, id").fetchall())
    for nb in nbs:
        nb["notes"] = db.rows_to_dicts(con.execute(
            "SELECT id, title, source_type, updated_at FROM notes "
            "WHERE notebook_id=? ORDER BY position, id", (nb["id"],)).fetchall())
    con.close()
    return {"notebooks": nbs}


@app.post("/api/notebooks")
def create_notebook(body: NotebookIn):
    con = db.connect()
    cur = con.execute(
        "INSERT INTO notebooks(name, emoji, created_at) VALUES(?,?,?)",
        (body.name, body.emoji, db.now()))
    con.commit(); nid = cur.lastrowid; con.close()
    return {"id": nid}


@app.delete("/api/notebooks/{nb_id}")
def delete_notebook(nb_id: int):
    con = db.connect()
    con.execute("DELETE FROM notebooks WHERE id=?", (nb_id,))
    con.commit(); con.close()
    return {"ok": True}


@app.post("/api/notes")
def create_note(body: NoteIn):
    con = db.connect()
    cur = con.execute(
        "INSERT INTO notes(notebook_id, title, content_md, created_at, updated_at) "
        "VALUES(?,?,?,?,?)",
        (body.notebook_id, body.title, body.content_md, db.now(), db.now()))
    con.commit(); nid = cur.lastrowid; con.close()
    return {"id": nid}


@app.get("/api/notes/{note_id}")
def get_note(note_id: int):
    con = db.connect()
    row = con.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    msgs = db.rows_to_dicts(con.execute(
        "SELECT role, content, created_at FROM ai_messages WHERE note_id=? "
        "ORDER BY id", (note_id,)).fetchall())
    con.close()
    if not row:
        raise HTTPException(404, "note not found")
    d = dict(row); d["ai_messages"] = msgs
    return d


@app.patch("/api/notes/{note_id}")
def patch_note(note_id: int, body: NotePatch):
    fields, vals = [], []
    for k in ("title", "content_md", "notebook_id"):
        v = getattr(body, k)
        if v is not None:
            fields.append(f"{k}=?"); vals.append(v)
    if not fields:
        return {"ok": True}
    fields.append("updated_at=?"); vals.append(db.now()); vals.append(note_id)
    con = db.connect()
    con.execute(f"UPDATE notes SET {', '.join(fields)} WHERE id=?", vals)
    con.commit(); con.close()
    return {"ok": True}


@app.delete("/api/notes/{note_id}")
def delete_note(note_id: int):
    con = db.connect()
    con.execute("DELETE FROM notes WHERE id=?", (note_id,))
    con.execute("DELETE FROM ai_messages WHERE note_id=?", (note_id,))
    con.commit(); con.close()
    return {"ok": True}


# ---------------- import ----------------

async def _save_imported(notebook_id: int, title: str, raw: str,
                         organize: bool, hint: str, source_type: str,
                         source_ref: str = "") -> dict:
    content = raw
    used_ai = False
    if organize:
        try:
            content = await ai.ask(ai.prompt_organize(raw, hint))
            used_ai = True
        except ai.AIError as e:
            content = raw  # fall back to raw text
            hint = str(e)
    if not title:
        for line in content.splitlines():
            if line.strip("# ").strip():
                title = line.strip("# ").strip()[:60]; break
        title = title or "导入的笔记"
    con = db.connect()
    cur = con.execute(
        "INSERT INTO notes(notebook_id, title, content_md, source_type, source_ref, "
        "created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (notebook_id, title, content, source_type, source_ref, db.now(), db.now()))
    con.commit(); nid = cur.lastrowid; con.close()
    return {"id": nid, "used_ai": used_ai, "warning": None if used_ai or not organize else hint}


@app.post("/api/import/text")
async def import_text(body: ImportText):
    if not body.text.strip():
        raise HTTPException(400, "empty text")
    return await _save_imported(body.notebook_id, body.title, body.text,
                                body.organize, body.hint, "paste")


@app.post("/api/import/url")
async def import_url(body: ImportUrl):
    try:
        title, text = await asyncio.to_thread(ingest.from_url, body.url)
    except Exception as e:
        raise HTTPException(400, f"抓取失败：{e}")
    return await _save_imported(body.notebook_id, title, text,
                                body.organize, body.hint, "url", body.url)


@app.post("/api/import/file")
async def import_file(notebook_id: int = Form(...), organize: bool = Form(True),
                      hint: str = Form(""), file: UploadFile = File(...)):
    data = await file.read()
    with tempfile.NamedTemporaryFile(suffix=Path(file.filename).suffix, delete=True) as tmp:
        try:
            text = await asyncio.to_thread(ingest.from_upload, file.filename, data, tmp.name)
        except Exception as e:
            raise HTTPException(400, str(e))
    title = Path(file.filename).stem
    return await _save_imported(notebook_id, title, text, organize, hint,
                                "file", file.filename)


# ---------------- translate & TTS ----------------

@app.get("/api/translate")
async def api_translate(text: str, tl: str = "zh-CN"):
    try:
        return await asyncio.to_thread(translate.translate, text, tl)
    except Exception as e:
        raise HTTPException(502, f"翻译服务不可用：{e}")


@app.get("/api/tts")
async def api_tts(text: str, tl: str = "en", slow: bool = False):
    try:
        audio = await asyncio.to_thread(translate.tts, text, tl, slow)
        return Response(content=audio, media_type="audio/mpeg")
    except Exception as e:
        raise HTTPException(502, f"TTS 不可用：{e}")


# ---------------- vocab ----------------

@app.get("/api/vocab")
def list_vocab():
    con = db.connect()
    rows = db.rows_to_dicts(con.execute(
        "SELECT * FROM vocab ORDER BY id DESC").fetchall())
    con.close()
    return {"vocab": rows}


@app.post("/api/vocab")
async def add_vocab(body: VocabIn):
    word = body.word.strip()
    if not word:
        raise HTTPException(400, "empty word")
    tr = ""
    try:
        tr = (await asyncio.to_thread(translate.translate, word, "zh-CN"))["translated"]
    except Exception:
        pass
    con = db.connect()
    cur = con.execute(
        "INSERT INTO vocab(word, context, translation, note_id, created_at) "
        "VALUES(?,?,?,?,?)", (word, body.context, tr, body.note_id, db.now()))
    con.commit(); vid = cur.lastrowid; con.close()
    return {"id": vid, "translation": tr}


@app.post("/api/vocab/{vid}/card")
async def gen_vocab_card(vid: int):
    con = db.connect()
    row = con.execute("SELECT * FROM vocab WHERE id=?", (vid,)).fetchone()
    con.close()
    if not row:
        raise HTTPException(404, "vocab not found")
    try:
        card = await ai.ask(ai.prompt_vocab_card(row["word"], row["context"]))
    except ai.AIError as e:
        raise HTTPException(502, str(e))
    con = db.connect()
    con.execute("UPDATE vocab SET card_md=? WHERE id=?", (card, vid))
    con.commit(); con.close()
    return {"card_md": card}


@app.patch("/api/vocab/{vid}")
def patch_vocab(vid: int, body: dict):
    if "status" in body:
        con = db.connect()
        con.execute("UPDATE vocab SET status=? WHERE id=?", (body["status"], vid))
        con.commit(); con.close()
    return {"ok": True}


@app.delete("/api/vocab/{vid}")
def delete_vocab(vid: int):
    con = db.connect()
    con.execute("DELETE FROM vocab WHERE id=?", (vid,))
    con.commit(); con.close()
    return {"ok": True}


# ---------------- AI ----------------

@app.post("/api/ai/ask")
async def ai_ask(body: AskIn):
    note_title = ""
    if body.note_id:
        con = db.connect()
        row = con.execute("SELECT title FROM notes WHERE id=?", (body.note_id,)).fetchone()
        con.close()
        note_title = row["title"] if row else ""
    if body.selection:
        prompt = ai.prompt_ask_selection(body.selection, body.question, note_title)
    else:
        prompt = (f"（上下文：用户在读笔记《{note_title}》）\n" if note_title else "") + body.question
    try:
        answer = await ai.ask(prompt, body.provider)
    except ai.AIError as e:
        raise HTTPException(502, str(e))
    if body.note_id:
        con = db.connect()
        con.execute("INSERT INTO ai_messages(note_id, role, content, created_at) VALUES(?,?,?,?)",
                    (body.note_id, "user", body.question or f"讲解：{body.selection[:80]}", db.now()))
        con.execute("INSERT INTO ai_messages(note_id, role, content, created_at) VALUES(?,?,?,?)",
                    (body.note_id, "assistant", answer, db.now()))
        con.commit(); con.close()
    return {"answer": answer}


@app.get("/api/status")
def status():
    return ai.provider_status()


@app.post("/api/settings")
def save_settings(body: SettingsIn):
    if body.ai_provider:
        db.set_setting("ai_provider", body.ai_provider)
    if body.claude_model:
        db.set_setting("claude_model", body.claude_model)
    return ai.provider_status()


# ---------------- static ----------------

@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")

app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
