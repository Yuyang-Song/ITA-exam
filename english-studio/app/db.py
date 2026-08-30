"""SQLite storage for English Studio."""
import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "studio.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS notebooks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  emoji TEXT DEFAULT '📒',
  position INTEGER DEFAULT 0,
  created_at REAL
);
CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  notebook_id INTEGER REFERENCES notebooks(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  content_md TEXT DEFAULT '',
  source_type TEXT DEFAULT 'manual',   -- manual | paste | file | pdf | url | image | seed
  source_ref TEXT DEFAULT '',
  position INTEGER DEFAULT 0,
  created_at REAL,
  updated_at REAL
);
CREATE TABLE IF NOT EXISTS vocab (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  word TEXT NOT NULL,
  context TEXT DEFAULT '',
  translation TEXT DEFAULT '',
  card_md TEXT DEFAULT '',
  note_id INTEGER,
  status TEXT DEFAULT 'new',           -- new | learning | known
  created_at REAL
);
CREATE TABLE IF NOT EXISTS ai_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  note_id INTEGER,
  role TEXT,                            -- user | assistant
  content TEXT,
  created_at REAL
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db() -> None:
    con = connect()
    con.executescript(SCHEMA)
    con.commit()
    con.close()


def now() -> float:
    return time.time()


def rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]


def get_setting(key: str, default: str = "") -> str:
    con = connect()
    row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    con.close()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    con = connect()
    con.execute(
        "INSERT INTO settings(key,value) VALUES(?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    con.commit()
    con.close()
