"""Ingest pipeline: turn various sources into raw text for notes.

v1 supports: pasted text, .md/.txt upload, PDF upload (pypdf), URL fetch.
Image OCR is stubbed for a later version.
"""
from __future__ import annotations

import html.parser
import re
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/126.0 Safari/537.36"


class _TextExtractor(html.parser.HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "header", "noscript", "svg"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and not self.title:
            self.title = data.strip()
        if self._skip_depth == 0:
            self.parts.append(data)


def from_url(url: str) -> tuple[str, str]:
    """Fetch a web page, return (title, plain_text)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read()
    text = raw.decode("utf-8", errors="replace")
    ex = _TextExtractor()
    ex.feed(text)
    body = re.sub(r"\n{3,}", "\n\n", "".join(ex.parts)).strip()
    body = re.sub(r"[ \t]{2,}", " ", body)
    return ex.title or url, body[:60000]


def from_pdf(path: str) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise RuntimeError(
            "PDF 导入需要可选组件 pypdf（终端跑一次：pip3 install --user pypdf）。"
            "或者把 PDF 里的文字复制出来，用「粘贴文本」导入。") from e
    reader = PdfReader(path)
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n\n".join(pages).strip()


def from_upload(filename: str, data: bytes, tmp_path: str) -> str:
    name = filename.lower()
    if name.endswith((".md", ".txt", ".markdown")):
        return data.decode("utf-8", errors="replace")
    if name.endswith(".pdf"):
        with open(tmp_path, "wb") as f:
            f.write(data)
        return from_pdf(tmp_path)
    raise RuntimeError(f"暂不支持的文件类型：{filename}（目前支持 .md .txt .pdf）")
