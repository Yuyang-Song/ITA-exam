"""AI provider layer.

Routes AI calls through CLI tools that use your existing subscriptions:
  - claude : Claude Code CLI (`claude -p`), uses your Claude Pro/Max subscription
  - codex  : OpenAI Codex CLI (`codex exec`), uses your ChatGPT subscription
  - mock   : canned responses, for testing without any CLI

Provider is chosen per-request or via the saved setting `ai_provider`.
"""
import asyncio
import json
import os
import shutil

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
    if DEFAULT_PROVIDER:
        return DEFAULT_PROVIDER
    return db.get_setting("ai_provider", "claude")


def provider_status() -> dict:
    return {
        "provider": get_provider(),
        "claude_cli": shutil.which("claude") is not None,
        "codex_cli": shutil.which("codex") is not None,
        "model": db.get_setting("claude_model", DEFAULT_CLAUDE_MODEL),
    }


async def _run(cmd: list[str], stdin_text: str | None = None) -> str:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE if stdin_text is not None else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(
            proc.communicate(stdin_text.encode() if stdin_text is not None else None),
            timeout=AI_TIMEOUT,
        )
    except asyncio.TimeoutError:
        proc.kill()
        raise AIError(f"AI 调用超时（>{AI_TIMEOUT}s）")
    if proc.returncode != 0:
        raise AIError(f"AI CLI 退出码 {proc.returncode}: {err.decode()[:500]}")
    return out.decode()


async def _ask_claude(prompt: str) -> str:
    if not shutil.which("claude"):
        raise AIError("找不到 claude 命令。请先安装并登录 Claude Code CLI。")
    model = db.get_setting("claude_model", DEFAULT_CLAUDE_MODEL)
    cmd = [
        "claude", "-p",
        "--model", model,
        "--output-format", "json",
        "--append-system-prompt", SYSTEM_STYLE,
        "--tools", "",
    ]
    out = await _run(cmd, stdin_text=prompt)
    try:
        data = json.loads(out)
        if isinstance(data, dict) and "result" in data:
            return str(data["result"]).strip()
    except json.JSONDecodeError:
        pass
    return out.strip()


async def _ask_codex(prompt: str) -> str:
    if not shutil.which("codex"):
        raise AIError("找不到 codex 命令。请先安装并登录 Codex CLI。")
    full = SYSTEM_STYLE + "\n\n---\n\n" + prompt
    out = await _run(["codex", "exec", "--skip-git-repo-check", full])
    return out.strip()


async def _ask_mock(prompt: str) -> str:
    await asyncio.sleep(0.1)
    return (
        "**（mock 模式）** AI 未接入，以下为占位回复。\n\n"
        "收到的请求开头：\n\n> " + prompt[:200].replace("\n", " ") + " …"
    )


async def ask(prompt: str, provider: str | None = None) -> str:
    p = provider or get_provider()
    if p == "claude":
        return await _ask_claude(prompt)
    if p == "codex":
        return await _ask_codex(prompt)
    return await _ask_mock(prompt)


# ---------- Task-specific prompt builders ----------

def prompt_organize(text: str, hint: str = "") -> str:
    return (
        "请把下面的原始材料整理成一篇适合复习的结构化学习笔记（Markdown）。要求：\n"
        "1. 起一个简洁的标题（用一级标题 #）。\n"
        "2. 分节组织，保留全部关键信息，不要编造。\n"
        "3. 重要的英语表达/句型用 **加粗**，并在旁边给中文注释。\n"
        "4. 结尾加一节「🔑 重点词汇与表达」表格：英文 | 释义 | 例句。\n"
        + (f"\n用户的整理要求：{hint}\n" if hint else "")
        + "\n--- 原始材料 ---\n\n" + text
    )


def prompt_vocab_card(word: str, context: str) -> str:
    return (
        f"为英语单词/短语 “{word}” 生成一张学习卡片（Markdown，不要一级标题）。包含：\n"
        "- **释义**：词性 + 音标(IPA) + 简明英文释义 + 中文释义\n"
        "- **语境**：结合下面给出的原句解释它在此处的含义\n"
        "- **例句**：2 个地道例句（附中文翻译）\n"
        "- **搭配/近义词**：常见搭配和易混近义词辨析\n"
        "- **词根词缀**：如有则简要说明\n"
        f"\n原句语境：{context or '（无）'}"
    )


def prompt_ask_selection(selection: str, question: str, note_title: str) -> str:
    return (
        f"用户正在阅读笔记《{note_title}》，选中了这段文字：\n\n"
        f"> {selection}\n\n"
        f"用户的问题：{question or '请讲解这段英语：含义、语法结构、值得学习的表达。'}"
    )
