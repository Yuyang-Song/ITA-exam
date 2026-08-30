"""English Studio — zero-dependency server (Python stdlib only).

Run:  python3 -m app.server        (no venv, no pip install)
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import ai, db, ingest, seed, translate

ROOT = Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("PORT", "8321"))

MIME = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8", ".png": "image/png",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
    ".ico": "image/x-icon", ".woff2": "font/woff2",
}


class ApiError(Exception):
    def __init__(self, status: int, msg: str):
        self.status, self.msg = status, msg


# ---------------- handlers (business logic, ported from FastAPI version) ----

def h_tree(q, body):
    con = db.connect()
    nbs = db.rows_to_dicts(con.execute(
        "SELECT * FROM notebooks ORDER BY position, id").fetchall())
    for nb in nbs:
        nb["notes"] = db.rows_to_dicts(con.execute(
            "SELECT id, title, source_type, updated_at FROM notes "
            "WHERE notebook_id=? ORDER BY position, id", (nb["id"],)).fetchall())
    con.close()
    return {"notebooks": nbs}


def h_notebook_create(q, body):
    con = db.connect()
    cur = con.execute("INSERT INTO notebooks(name, emoji, created_at) VALUES(?,?,?)",
                      (body["name"], body.get("emoji", "📒"), db.now()))
    con.commit(); nid = cur.lastrowid; con.close()
    return {"id": nid}


def h_notebook_delete(q, body, nb_id):
    con = db.connect()
    con.execute("DELETE FROM notebooks WHERE id=?", (nb_id,))
    con.commit(); con.close()
    return {"ok": True}


def h_note_create(q, body):
    con = db.connect()
    cur = con.execute(
        "INSERT INTO notes(notebook_id, title, content_md, created_at, updated_at) VALUES(?,?,?,?,?)",
        (body["notebook_id"], body.get("title", "未命名笔记"), body.get("content_md", ""), db.now(), db.now()))
    con.commit(); nid = cur.lastrowid; con.close()
    return {"id": nid}


def h_note_get(q, body, note_id):
    con = db.connect()
    row = con.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    msgs = db.rows_to_dicts(con.execute(
        "SELECT role, content, created_at FROM ai_messages WHERE note_id=? ORDER BY id",
        (note_id,)).fetchall())
    con.close()
    if not row:
        raise ApiError(404, "note not found")
    d = dict(row); d["ai_messages"] = msgs
    return d


def h_note_patch(q, body, note_id):
    fields, vals = [], []
    for k in ("title", "content_md", "notebook_id"):
        if body.get(k) is not None:
            fields.append(k + "=?"); vals.append(body[k])
    if fields:
        fields.append("updated_at=?"); vals.append(db.now()); vals.append(note_id)
        con = db.connect()
        con.execute("UPDATE notes SET " + ", ".join(fields) + " WHERE id=?", vals)
        con.commit(); con.close()
    return {"ok": True}


def h_note_delete(q, body, note_id):
    con = db.connect()
    con.execute("DELETE FROM notes WHERE id=?", (note_id,))
    con.execute("DELETE FROM ai_messages WHERE note_id=?", (note_id,))
    con.commit(); con.close()
    return {"ok": True}


def _save_imported(notebook_id, title, raw, organize, hint, source_type, source_ref=""):
    content, used_ai, warn = raw, False, None
    if organize:
        try:
            content = ai.ask(ai.prompt_organize(raw, hint))
            used_ai = True
        except ai.AIError as e:
            content, warn = raw, str(e)
    if not title:
        for line in content.splitlines():
            if line.strip("# ").strip():
                title = line.strip("# ").strip()[:60]; break
        title = title or "导入的笔记"
    con = db.connect()
    cur = con.execute(
        "INSERT INTO notes(notebook_id, title, content_md, source_type, source_ref, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (notebook_id, title, content, source_type, source_ref, db.now(), db.now()))
    con.commit(); nid = cur.lastrowid; con.close()
    return {"id": nid, "used_ai": used_ai, "warning": warn}


def h_import_text(q, body):
    if not body.get("text", "").strip():
        raise ApiError(400, "empty text")
    return _save_imported(body["notebook_id"], body.get("title", ""), body["text"],
                          body.get("organize", True), body.get("hint", ""), "paste")


def h_import_url(q, body):
    try:
        title, text = ingest.from_url(body["url"])
    except Exception as e:
        raise ApiError(400, "抓取失败：%s" % e)
    return _save_imported(body["notebook_id"], title, text,
                          body.get("organize", True), body.get("hint", ""), "url", body["url"])


def h_import_file(q, body):
    # raw bytes in body["_raw"], filename from X-Filename header (body["_filename"])
    filename = body.get("_filename") or "upload.txt"
    data = body["_raw"]
    with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix, delete=True) as tmp:
        try:
            text = ingest.from_upload(filename, data, tmp.name)
        except Exception as e:
            raise ApiError(400, str(e))
    return _save_imported(int(q.get("notebook_id", "0")), Path(filename).stem, text,
                          q.get("organize", "true") == "true", q.get("hint", ""),
                          "file", filename)


def h_translate(q, body):
    try:
        return translate.translate(q.get("text", ""), q.get("tl", "zh-CN"))
    except Exception as e:
        raise ApiError(502, "翻译服务不可用：%s" % e)


def h_tts(q, body):
    try:
        audio = translate.tts(q.get("text", ""), q.get("tl", "en"), q.get("slow") == "true")
        return ("audio/mpeg", audio)
    except Exception as e:
        raise ApiError(502, "TTS 不可用：%s" % e)


def h_vocab_list(q, body):
    con = db.connect()
    rows = db.rows_to_dicts(con.execute("SELECT * FROM vocab ORDER BY id DESC").fetchall())
    con.close()
    return {"vocab": rows}


def h_vocab_add(q, body):
    word = body.get("word", "").strip()
    if not word:
        raise ApiError(400, "empty word")
    tr = ""
    try:
        tr = translate.translate(word, "zh-CN")["translated"]
    except Exception:
        pass
    con = db.connect()
    cur = con.execute(
        "INSERT INTO vocab(word, context, translation, note_id, created_at) VALUES(?,?,?,?,?)",
        (word, body.get("context", ""), tr, body.get("note_id"), db.now()))
    con.commit(); vid = cur.lastrowid; con.close()
    return {"id": vid, "translation": tr}


def h_vocab_card(q, body, vid):
    con = db.connect()
    row = con.execute("SELECT * FROM vocab WHERE id=?", (vid,)).fetchone()
    con.close()
    if not row:
        raise ApiError(404, "vocab not found")
    try:
        card = ai.ask(ai.prompt_vocab_card(row["word"], row["context"]))
    except ai.AIError as e:
        raise ApiError(502, str(e))
    con = db.connect()
    con.execute("UPDATE vocab SET card_md=? WHERE id=?", (card, vid))
    con.commit(); con.close()
    return {"card_md": card}


def h_vocab_patch(q, body, vid):
    if "status" in body:
        con = db.connect()
        con.execute("UPDATE vocab SET status=? WHERE id=?", (body["status"], vid))
        con.commit(); con.close()
    return {"ok": True}


def h_vocab_delete(q, body, vid):
    con = db.connect()
    con.execute("DELETE FROM vocab WHERE id=?", (vid,))
    con.commit(); con.close()
    return {"ok": True}


def h_ai_ask(q, body):
    note_id = body.get("note_id")
    note_title = ""
    if note_id:
        con = db.connect()
        row = con.execute("SELECT title FROM notes WHERE id=?", (note_id,)).fetchone()
        con.close()
        note_title = row["title"] if row else ""
    selection = body.get("selection", "")
    question = body.get("question", "")
    if selection:
        prompt = ai.prompt_ask_selection(selection, question, note_title)
    else:
        prompt = ("（上下文：用户在读笔记《%s》）\n" % note_title if note_title else "") + question
    try:
        answer = ai.ask(prompt, body.get("provider"))
    except ai.AIError as e:
        raise ApiError(502, str(e))
    if note_id:
        con = db.connect()
        con.execute("INSERT INTO ai_messages(note_id, role, content, created_at) VALUES(?,?,?,?)",
                    (note_id, "user", question or "讲解：" + selection[:80], db.now()))
        con.execute("INSERT INTO ai_messages(note_id, role, content, created_at) VALUES(?,?,?,?)",
                    (note_id, "assistant", answer, db.now()))
        con.commit(); con.close()
    return {"answer": answer}


def h_status(q, body):
    return ai.provider_status()


def h_settings(q, body):
    if body.get("ai_provider"):
        db.set_setting("ai_provider", body["ai_provider"])
    if body.get("claude_model"):
        db.set_setting("claude_model", body["claude_model"])
    return ai.provider_status()


ROUTES = [
    ("GET",    r"^/api/tree$",             h_tree),
    ("POST",   r"^/api/notebooks$",        h_notebook_create),
    ("DELETE", r"^/api/notebooks/(\d+)$",  h_notebook_delete),
    ("POST",   r"^/api/notes$",            h_note_create),
    ("GET",    r"^/api/notes/(\d+)$",      h_note_get),
    ("PATCH",  r"^/api/notes/(\d+)$",      h_note_patch),
    ("DELETE", r"^/api/notes/(\d+)$",      h_note_delete),
    ("POST",   r"^/api/import/text$",      h_import_text),
    ("POST",   r"^/api/import/url$",       h_import_url),
    ("POST",   r"^/api/import/file$",      h_import_file),
    ("GET",    r"^/api/translate$",        h_translate),
    ("GET",    r"^/api/tts$",              h_tts),
    ("GET",    r"^/api/vocab$",            h_vocab_list),
    ("POST",   r"^/api/vocab$",            h_vocab_add),
    ("POST",   r"^/api/vocab/(\d+)/card$", h_vocab_card),
    ("PATCH",  r"^/api/vocab/(\d+)$",      h_vocab_patch),
    ("DELETE", r"^/api/vocab/(\d+)$",      h_vocab_delete),
    ("POST",   r"^/api/ai/ask$",           h_ai_ask),
    ("GET",    r"^/api/status$",           h_status),
    ("POST",   r"^/api/settings$",         h_settings),
]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quieter logs
        if "/api/" in (args[0] if args else ""):
            super().log_message(fmt, *args)

    def _send(self, status, ctype, payload: bytes):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store" if ctype.startswith("application/json") else "max-age=3600")
        self.end_headers()
        self.wfile.write(payload)

    def _json(self, status, obj):
        self._send(status, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode())

    def _static(self, path: str):
        if path == "/":
            path = "/static/index.html"
        rel = path.lstrip("/")
        f = (ROOT / rel).resolve()
        if not str(f).startswith(str(ROOT)) or not f.is_file():
            self._json(404, {"detail": "not found"}); return
        self._send(200, MIME.get(f.suffix.lower(), "application/octet-stream"), f.read_bytes())

    def _dispatch(self, method):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        if method == "GET" and (path == "/" or path.startswith("/static/")):
            self._static(path); return
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        body = {}
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if raw:
            ctype = self.headers.get("Content-Type", "")
            if ctype.startswith("application/json"):
                try:
                    body = json.loads(raw.decode())
                except Exception:
                    self._json(400, {"detail": "bad json"}); return
            else:  # raw file upload
                body = {"_raw": raw,
                        "_filename": urllib.parse.unquote(self.headers.get("X-Filename", ""))}
        for m, pattern, fn in ROUTES:
            if m != method:
                continue
            match = re.match(pattern, path)
            if match:
                try:
                    result = fn(q, body, *[int(g) for g in match.groups()])
                except ApiError as e:
                    self._json(e.status, {"detail": e.msg}); return
                except Exception as e:  # noqa: BLE001
                    self._json(500, {"detail": "%s: %s" % (type(e).__name__, e)}); return
                if isinstance(result, tuple):  # (ctype, bytes)
                    self._send(200, result[0], result[1])
                else:
                    self._json(200, result)
                return
        self._json(404, {"detail": "not found"})

    def do_GET(self):    self._dispatch("GET")
    def do_POST(self):   self._dispatch("POST")
    def do_PATCH(self):  self._dispatch("PATCH")
    def do_DELETE(self): self._dispatch("DELETE")


def main():
    db.init_db()
    seed.seed_if_empty()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("English Studio running:  http://localhost:%d" % PORT)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
