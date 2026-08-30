"""AI provider layer (stdlib only, synchronous).

Routes AI calls through CLI tools that use your existing subscriptions:
  - claude : Claude Code CLI (`claude -p`), uses your Claude Pro/Max subscription
  - codex  : OpenAI Codex CLI (`codex exec`), uses your ChatGPT subscription
  - mock   : canned responses, for testing without any CLI
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess

from . import db

DEFAULT_PROVIDER = os.environ.get("AI_PROVIDER", "")  # overrides setting if set
DEFAULT_CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "sonnet")
AI_TIMEOUT = int(os.environ.get("AI_TIMEOUT", "180"))

SYSTEM_STYLE = (
    "You are the AI tutor inside a personal English-learning note platform. "
    "The user is a Chinese-speaking graduate student at UT Austin preparing for "
    "the ITA oral English exam and improving English generally. "
    "Answer in clear, well-structured Markdown. Use Chinese for explanations "
    "and English for the language material itself (examples, definitions, "
    "collocations), unless asked otherwise. Be concise but complete. "
    "Never use tools; just answer with text."
)


class AIError(Exception):
    pass


def get_provider() -> str:
    return DEFAULT_PROVIDER or db.get_setting("ai_provider", "claude")


def _which(cmd: str):
    """shutil.which with common macOS GUI-launch paths added."""
    extra = os.pathsep.join([
        os.environ.get("PATH", ""),
        "/opt/homebrew/bin", "/usr/local/bin",
        os.path.expanduser("~/.local/bin"),
        os.path.expanduser("~/.claude/local"),
        os.path.expanduser("~/bin"),
    ])
    return shutil.which(cmd, path=extra)


def provider_status() -> dict:
    return {
        "provider": get_provider(),
        "claude_cli": _which("claude") is not None,
        "codex_cli": _which("codex") is not None,
        "model": db.get_setting("claude_model", DEFAULT_CLAUDE_MODEL),
    }


def _run(cmd: list, stdin_text: str = "") -> str:
    try:
        proc = subprocess.run(
            cmd, input=stdin_text.encode() if stdin_text else None,
            capture_output=True, timeout=AI_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise AIError("AI 调用超时（>%ds）" % AI_TIMEOUT)
    if proc.returncode != 0:
        raise AIError("AI CLI 退出码 %d: %s" % (proc.returncode, proc.stderr.decode()[:500]))
    return proc.stdout.decode()


def _ask_claude(prompt: str) -> str:
    exe = _which("claude")
    if not exe:
        raise AIError("找不到 claude 命令。请先安装并登录 Claude Code CLI。")
    model = db.get_setting("claude_model", DEFAULT_CLAUDE_MODEL)
    out = _run([exe, "-p", "--model", model, "--output-format", "json",
                "--append-system-prompt", SYSTEM_STYLE, "--tools", ""],
               stdin_text=prompt)
    try:
        data = json.loads(out)
        if isinstance(data, dict) and "result" in data:
            return str(data["result"]).strip()
    except json.JSONDecodeError:
        pass
    return out.strip()


def _ask_codex(prompt: str) -> str:
    exe = _which("codex")
    if not exe:
        raise AIError("找不到 codex 命令。请先安装并登录 Codex CLI。")
    full = SYSTEM_STYLE + "\n\n---\n\n" + prompt
    return _run([exe, "exec", "--skip-git-repo-check", full]).strip()


def _ask_mock(prompt: str) -> str:
    return ("**（mock 模式）** AI 未接入，以下为占位回复。\n\n"
            "收到的请求开头：\n\n> " + prompt[:200].replace("\n", " ") + " …")


def ask(prompt: str, provider: str = None) -> str:
    p = provider or get_provider()
    if p == "claude":
        return _ask_claude(prompt)
    if p == "codex":
        return _ask_codex(prompt)
    return _ask_mock(prompt)


# ---------- Task-specific prompt builders ----------

def prompt_organize(text: str, hint: str = "") -> str:
    return (
        "请把下面的原始材料整理成一篇适合复习的结构化学习笔记（Markdown）。要求：\n"
        "1. 起一个简洁的标题（用一级标题 #）。\n"
        "2. 分节组织，保留全部关键信息，不要编造。\n"
        "3. 重要的英语表达/句型用 **加粗**，并在旁边给中文注释。\n"
        "4. 结尾加一节「🔑 重点词汇与表达」表格：英文 | 释义 | 例句。\n"
        + ("\n用户的整理要求：%s\n" % hint if hint else "")
        + "\n--- 原始材料 ---\n\n" + text
    )


def prompt_vocab_card(word: str, context: str) -> str:
    return (
        "为英语单词/短语 “%s” 生成一张学习卡片（Markdown，不要一级标题）。包含：\n" % word
        + "- **释义**：词性 + 音标(IPA) + 简明英文释义 + 中文释义\n"
        "- **语境**：结合下面给出的原句解释它在此处的含义\n"
        "- **例句**：2 个地道例句（附中文翻译）\n"
        "- **搭配/近义词**：常见搭配和易混近义词辨析\n"
        "- **词根词缀**：如有则简要说明\n"
        "\n原句语境：%s" % (context or "（无）")
    )


def prompt_ask_selection(selection: str, question: str, note_title: str) -> str:
    return (
        "用户正在阅读笔记《%s》，选中了这段文字：\n\n> %s\n\n用户的问题：%s"
        % (note_title, selection,
           question or "请讲解这段英语：含义、语法结构、值得学习的表达。")
    )
