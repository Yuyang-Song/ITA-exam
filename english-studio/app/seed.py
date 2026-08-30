"""Seed the database with ITA study materials on first run."""
import re
from pathlib import Path

from . import db

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"


def _fix_assets(text: str) -> str:
    return text.replace("../assets/", "/static/seed-assets/")


def _add_note(con, nb_id: int, title: str, content: str, pos: int):
    con.execute(
        "INSERT INTO notes(notebook_id, title, content_md, source_type, position, "
        "created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (nb_id, title, _fix_assets(content), "seed", pos, db.now(), db.now()))


def _add_notebook(con, name: str, emoji: str, pos: int) -> int:
    cur = con.execute(
        "INSERT INTO notebooks(name, emoji, position, created_at) VALUES(?,?,?,?)",
        (name, emoji, pos, db.now()))
    return cur.lastrowid


def seed_if_empty() -> bool:
    con = db.connect()
    n = con.execute("SELECT COUNT(*) c FROM notebooks").fetchone()["c"]
    if n > 0:
        con.close()
        return False

    def read(name: str) -> str:
        p = SEED_DIR / name
        return p.read_text(encoding="utf-8") if p.exists() else ""

    inbox = _add_notebook(con, "收集箱", "📥", 0)
    _add_note(con, inbox, "欢迎使用 English Studio", WELCOME, 0)

    ita = _add_notebook(con, "ITA 备考", "🎓", 1)
    for i, (title, fname) in enumerate([
        ("ITA 从零到通过指南", "ITA-zero-to-pass-guide.zh.md"),
        ("ITA Screening 官方说明", "ITA-Screening-Directions.md"),
        ("Task1 自我介绍关键词", "KW-Self-Intro.md"),
    ]):
        content = read(fname)
        if content:
            _add_note(con, ita, title, content, i)

    bank = _add_notebook(con, "TA 表达库", "🗣", 2)
    for i, (title, fname) in enumerate([
        ("TA 课堂表达库", "TA-expression-bank.zh.md"),
        ("表达库深化报告", "TA-expression-bank-deepening-report.zh.md"),
    ]):
        content = read(fname)
        if content:
            _add_note(con, bank, title, content, i)

    task3 = _add_notebook(con, "Task3 图表模板答案", "📊", 3)
    t3dir = SEED_DIR / "task3"
    if t3dir.exists():
        for i, p in enumerate(sorted(t3dir.glob("*.md"))):
            text = p.read_text(encoding="utf-8")
            m = re.match(r"#\s*(.+)", text)
            title = m.group(1).strip() if m else p.stem
            _add_note(con, task3, title, text, i)

    _add_notebook(con, "词汇与语法", "📚", 4)

    con.commit()
    con.close()
    return True


WELCOME = """
# 👋 欢迎使用 English Studio

这是你的个人英语学习工作台。左边是笔记本，中间是阅读区，右边可以呼出 **AI 助教**。

## 怎么用

1. **阅读**：左侧已经导入了你的 ITA 备考资料（指南、表达库、Task3 的 26 篇图表模板答案）。
2. **划词**：在正文里用鼠标框选任何文字，会弹出小工具条：
   - **🔊 发音** — 立刻朗读选中的英文（主要用它来听发音）
   - **译 翻译** — Google 翻译 + 词典释义，同时自动朗读
   - **＋ 生词** — 加入生词本，之后可以让 AI 生成完整的记忆卡片
   - **✨ 问 AI** — 让 AI 讲解这句话的语法、用法、值得学的表达
3. **导入**：点左上「⬇️ 导入资料」，粘贴文本 / 网页 URL / 上传 .md .txt .pdf，AI 会自动整理成结构化笔记。
4. **AI 助教**：右上「✨ AI 助教」可以就当前笔记随时提问。AI 走你本机的 Claude Code（或 Codex）订阅，不额外花钱。

> Try it now: select this English sentence and click the speaker button to hear the pronunciation.

祝备考顺利！🎓
"""
