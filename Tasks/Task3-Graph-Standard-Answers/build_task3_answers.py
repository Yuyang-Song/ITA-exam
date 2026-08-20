#!/usr/bin/env python3
"""从审核后的主 Markdown 生成 Task 3 的逐题资料与合订 PDF。"""

from __future__ import annotations

import argparse
import html
import os
import re
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image as PILImage
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Image as PDFImage
from reportlab.platypus import NextPageTemplate, PageBreak, Paragraph, Spacer


ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[1]
SOURCE_DIR = ROOT.parent / "Task3-Graph"
MASTER_MD = ROOT / "Task3-Graph-26-Model-Answers.master.md"
ASSET_DIR = ROOT / "assets"
INDIVIDUAL_DIR = ROOT / "individual"
COMBINED_DIR = ROOT / "combined"
COMBINED_MD = COMBINED_DIR / "Task3-Graph-26-Model-Answers.zh.md"
COMBINED_PDF = COMBINED_DIR / "Task3-Graph-26-Model-Answers.zh.pdf"

sys.path.insert(0, str(REPO_ROOT))
import build_pdfs as pdf_base  # noqa: E402


EXCLUDED_SOURCE_FILES = {
    "Task3 Graph.docx",
    "T3 Description of a Graph handout.docx",
}
QUESTION_HEADING = re.compile(r"(?m)^#\s+(\d{2})\.\s+(.+?)\s*$")
IMAGE_MARKER = "{{IMAGE}}"
IMAGE_LINE = re.compile(r"^!\[(.*?)\]\((.*?)\)\s*$")
INLINE_TOKEN = re.compile(r"(\*\*.+?\*\*|(?<!\*)\*[^*\n]+?\*(?!\*)|`.+?`)")


def source_sort_key(path: Path) -> tuple[int, int | str]:
    """有原编号的题目按数字排序，其余按文件名排序。"""
    match = re.match(r"^(\d+)\)", path.name)
    if match:
        return (0, int(match.group(1)))
    return (1, path.name.casefold())


def source_questions() -> list[Path]:
    questions = sorted(
        (path for path in SOURCE_DIR.glob("*.docx") if path.name not in EXCLUDED_SOURCE_FILES),
        key=source_sort_key,
    )
    if len(questions) != 26:
        raise ValueError(f"预期 26 个图表题，实际找到 {len(questions)} 个：{SOURCE_DIR}")
    return questions


def slug_for(index: int, source: Path) -> str:
    stem = re.sub(r"^\d+\)\s*", "", source.stem)
    slug = re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-").lower()
    return f"{index:02d}_{slug}"


def split_master(text: str) -> list[tuple[int, str, str]]:
    """把主稿按一级题目标题拆开。"""
    matches = list(QUESTION_HEADING.finditer(text))
    if len(matches) != 26:
        raise ValueError(f"主稿必须包含 26 个形如 '# 01. Title' 的题目，实际为 {len(matches)} 个")
    sections: list[tuple[int, str, str]] = []
    for position, match in enumerate(matches):
        index = int(match.group(1))
        if index != position + 1:
            raise ValueError(f"题号不连续：位置 {position + 1} 的题号是 {index:02d}")
        end = matches[position + 1].start() if position + 1 < len(matches) else len(text)
        sections.append((index, match.group(2).strip(), text[match.start() : end].strip() + "\n"))
    return sections


def extract_graph(source: Path, destination: Path) -> None:
    """从原 DOCX 无损提取唯一的图表图片。"""
    with ZipFile(source) as archive:
        media = [
            name
            for name in archive.namelist()
            if name.startswith("word/media/") and not name.endswith("/")
        ]
        if len(media) != 1:
            raise ValueError(f"{source.name} 应包含一张图，实际找到 {len(media)} 张")
        payload = archive.read(media[0])
    atomic_write_bytes(destination, payload)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(payload)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def english_word_count(markdown: str) -> int:
    match = re.search(
        r"(?ms)^## English Model Answer\s*$\n(.*?)(?=^##\s+)",
        markdown,
    )
    if not match:
        raise ValueError("缺少 '## English Model Answer' 章节")
    body = re.sub(r"(?m)^#{1,6}\s+.*$", "", match.group(1))
    body = re.sub(r"[*_`]", "", body)
    return len(re.findall(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)*\b|\b\d+(?:[.,]\d+)*%?\b", body))


def validate_section(index: int, section: str, source: Path) -> None:
    """防止答案与原图错位，或生成时漏掉必要章节。"""
    source_match = re.search(r"(?m)^> 原始文件：`([^`]+)`", section)
    if not source_match or source_match.group(1) != source.name:
        found = source_match.group(1) if source_match else "<missing>"
        raise ValueError(f"第 {index:02d} 题原文件映射错误：主稿={found}，实际={source.name}")
    if section.count(IMAGE_MARKER) != 1 or section.count("{{WORD_COUNT}}") != 1:
        raise ValueError(f"第 {index:02d} 题必须各包含一个 IMAGE 与 WORD_COUNT 占位符")
    for heading in ("## 图表事实卡", "## English Model Answer", "## 中文理解", "## 发音与数字提示", "## 数据边界与核验"):
        if heading not in section:
            raise ValueError(f"第 {index:02d} 题缺少章节：{heading}")


def set_run_font(
    run,
    *,
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
    code: bool = False,
) -> None:
    font_name = "DejaVu Sans Mono" if code else "Aptos"
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_inline_markdown(paragraph, text: str) -> None:
    position = 0
    for match in INLINE_TOKEN.finditer(text):
        if match.start() > position:
            set_run_font(paragraph.add_run(text[position : match.start()]))
        token = match.group(0)
        if token.startswith("**"):
            set_run_font(paragraph.add_run(token[2:-2]), bold=True)
        elif token.startswith("*"):
            set_run_font(paragraph.add_run(token[1:-1]), italic=True)
        else:
            set_run_font(paragraph.add_run(token[1:-1]), code=True)
        position = match.end()
    if position < len(text):
        set_run_font(paragraph.add_run(text[position:]))


def configure_document(document: Document, title: str) -> None:
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    section.top_margin = section.bottom_margin = Inches(0.65)
    section.left_margin = section.right_margin = Inches(0.72)
    section.header_distance = Inches(0.28)
    section.footer_distance = Inches(0.28)
    document.core_properties.title = title
    document.core_properties.author = "ITA-resources learning guide"
    document.core_properties.subject = "UT Austin ITA Task 3 graph model answers"

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.16
    for name, size, color in (
        ("Title", 21, "123B5D"),
        ("Heading 1", 16, "185FA5"),
        ("Heading 2", 13, "0B7A75"),
        ("Heading 3", 11, "A33A32"),
    ):
        style = styles[name]
        style.font.name = "Aptos Display"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run_font(header.add_run("ITA Task 3 · Graph Model Answer"), size=8)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(footer.add_run("非官方学习资料 · 请按自己的自然语速练习"), size=8)


def add_docx_image(document: Document, image_path: Path) -> None:
    with PILImage.open(image_path) as image:
        width_px, height_px = image.size
        # 部分原题 JPEG 以 ICC APP2 段开头，python-docx 会误判格式；
        # 仅对 DOCX 内嵌副本做无损 PNG 规范化，assets 中原始字节保持不变。
        normalized = BytesIO()
        image.convert("RGB").save(normalized, format="PNG", optimize=True)
        normalized.seek(0)
    max_width, max_height = 6.55, 8.15
    scale = min(max_width / width_px, max_height / height_px)
    width = Inches(width_px * scale)
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run().add_picture(normalized, width=width)
    caption = document.add_paragraph("原始练习图（从题目 DOCX 无损提取）")
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in caption.runs:
        set_run_font(run, size=8)


def markdown_to_docx(markdown: str, markdown_path: Path, output: Path, title: str) -> None:
    document = Document()
    configure_document(document, title)
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue
        image = IMAGE_LINE.match(line)
        if image:
            add_docx_image(document, (markdown_path.parent / image.group(2)).resolve())
            continue
        heading = re.match(r"^(#{1,4})\s+(.+)$", line)
        if heading:
            level = len(heading.group(1))
            if level == 1:
                paragraph = document.add_paragraph(style="Title")
            else:
                paragraph = document.add_paragraph(style=f"Heading {min(level - 1, 3)}")
            add_inline_markdown(paragraph, heading.group(2))
            continue
        if line.startswith(">"):
            paragraph = document.add_paragraph(style="Quote")
            add_inline_markdown(paragraph, line[1:].strip())
            continue
        bullet = re.match(r"^[-*]\s+(.+)$", line)
        if bullet:
            paragraph = document.add_paragraph(style="List Bullet")
            add_inline_markdown(paragraph, bullet.group(1))
            continue
        paragraph = document.add_paragraph()
        add_inline_markdown(paragraph, line)

    output.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".docx", dir=output.parent)
    os.close(handle)
    try:
        document.save(temporary)
        os.chmod(temporary, 0o644)
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def pdf_image(path: Path) -> PDFImage:
    with PILImage.open(path) as image:
        width_px, height_px = image.size
    max_width, max_height = pdf_base.CONTENT_W, 185 * mm
    scale = min(max_width / width_px, max_height / height_px)
    image = PDFImage(str(path), width=width_px * scale, height=height_px * scale)
    image.hAlign = "CENTER"
    return image


_BASE_PDF_ESCAPE = pdf_base.escape_pdf_text


def pdf_escape_text(value: str) -> str:
    """避免 CID 字体把英文弯引号渲染成异常宽的空隙。"""
    return _BASE_PDF_ESCAPE(value.replace("“", '"').replace("”", '"'))


def pdf_inline_markup(text: str) -> str:
    """在旧 PDF 构建器的行内语法上，仅补充单星号斜体。"""
    token_re = re.compile(
        r"(`[^`]+`|\*\*[^*]+\*\*|(?<!\*)\*[^*\n]+\*(?!\*)|\[[^]]+\]\([^)]+\))"
    )
    output: list[str] = []
    position = 0
    for match in token_re.finditer(text):
        output.append(pdf_base.escape_pdf_text(text[position : match.start()]))
        token = match.group(0)
        if token.startswith("`"):
            output.append(f'<font color="#8A2D2A">{pdf_base.escape_pdf_text(token[1:-1])}</font>')
        elif token.startswith("**"):
            output.append(f"<b>{pdf_base.escape_pdf_text(token[2:-2])}</b>")
        elif token.startswith("*"):
            output.append(f"<i>{pdf_base.escape_pdf_text(token[1:-1])}</i>")
        else:
            label, url = re.match(r"\[([^]]+)\]\(([^)]+)\)", token).groups()
            output.append(
                f'<link href="{html.escape(url, quote=True)}" color="#185FA5">'
                f"{pdf_base.escape_pdf_text(label)}</link>"
            )
        position = match.end()
    output.append(pdf_base.escape_pdf_text(text[position:]))
    return "".join(output)


# 不修改仓库已有构建器文件，只为本脚本的渲染过程增加斜体支持。
pdf_base.escape_pdf_text = pdf_escape_text
pdf_base.inline_markup = pdf_inline_markup


def markdown_pdf_flowables(markdown: str, markdown_path: Path) -> list:
    """复用主项目 Markdown 渲染器，只补充图片语法。"""
    story: list = []
    pending: list[str] = []

    def flush() -> None:
        if not pending:
            return
        flowables = pdf_base.markdown_to_flowables("\n".join(pending), skip_title=False)
        for flowable in flowables:
            if isinstance(flowable, Paragraph) and flowable.style.name != "H1ZH":
                flowable.outline_level = None
                flowable.toc_level = None
        story.extend(flowables)
        pending.clear()

    for raw_line in markdown.splitlines():
        image = IMAGE_LINE.match(raw_line.strip())
        if image:
            flush()
            path = (markdown_path.parent / image.group(2)).resolve()
            story.extend(
                [
                    Spacer(1, 3 * mm),
                    pdf_image(path),
                    Paragraph("原始练习图（从题目 DOCX 无损提取）", pdf_base.STYLES["small"]),
                    Spacer(1, 5 * mm),
                ]
            )
        else:
            pending.append(raw_line)
    flush()
    return story


def build_combined_pdf(items: list[tuple[str, Path]]) -> None:
    title = "ITA Task 3 图表题：26 题标准示范答案"
    story = [
        Spacer(1, 42 * mm),
        Paragraph(title, pdf_base.STYLES["cover_title"]),
        Spacer(1, 8 * mm),
        Paragraph("原图 · 六步英语示范 · 中文理解 · 发音与数字提示", pdf_base.STYLES["cover_subtitle"]),
        Spacer(1, 23 * mm),
        Paragraph(
            "本资料依据本地 Task 3 模板编写。每题示范用于练习清楚、自然的 2–3 分钟口头描述；"
            "图表解读不只有一种正确说法，请优先依据图中证据，并用 may、might、could 等表达谨慎推断。",
            pdf_base.STYLES["quote"],
        ),
        NextPageTemplate("Body"),
        PageBreak(),
    ]
    story.extend(pdf_base.toc_story())
    for position, (_, markdown_path) in enumerate(items):
        if position:
            story.append(PageBreak())
        story.extend(markdown_pdf_flowables(markdown_path.read_text(encoding="utf-8"), markdown_path))

    COMBINED_DIR.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{COMBINED_PDF.name}.", suffix=".tmp", dir=COMBINED_DIR)
    os.close(handle)
    try:
        document = pdf_base.GuideDocTemplate(
            temporary,
            guide_title="ITA Task 3 图表题标准示范答案",
            guide_subtitle="26 graphs with bilingual model answers",
            pagesize=A4,
            leftMargin=pdf_base.LEFT,
            rightMargin=pdf_base.RIGHT,
            topMargin=pdf_base.TOP,
            bottomMargin=pdf_base.BOTTOM,
            title=title,
            author="ITA-resources learning guide",
            subject="UT Austin ITA Task 3 graph model answers",
        )
        document.multiBuild(story)
        os.chmod(temporary, 0o644)
        os.replace(temporary, COMBINED_PDF)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def build() -> None:
    master = MASTER_MD.read_text(encoding="utf-8")
    sources = source_questions()
    sections = split_master(master)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    INDIVIDUAL_DIR.mkdir(parents=True, exist_ok=True)
    COMBINED_DIR.mkdir(parents=True, exist_ok=True)

    generated: list[tuple[str, Path]] = []
    word_counts: list[tuple[int, int]] = []
    for (index, title, section), source in zip(sections, sources, strict=True):
        validate_section(index, section, source)
        slug = slug_for(index, source)
        with ZipFile(source) as archive:
            media = [name for name in archive.namelist() if name.startswith("word/media/") and not name.endswith("/")]
            extension = Path(media[0]).suffix.lower()
        asset = ASSET_DIR / f"{slug}{extension}"
        extract_graph(source, asset)

        relative_image = f"../assets/{asset.name}"
        final_markdown = section.replace(IMAGE_MARKER, f"![{html.escape(title)}]({relative_image})")
        count = english_word_count(final_markdown)
        if not 240 <= count <= 340:
            raise ValueError(f"第 {index:02d} 题英语示范为 {count} 词，不在 240–340 词校验范围")
        final_markdown = final_markdown.replace("{{WORD_COUNT}}", str(count))

        markdown_path = INDIVIDUAL_DIR / f"{slug}.md"
        docx_path = INDIVIDUAL_DIR / f"{slug}.docx"
        atomic_write_text(markdown_path, final_markdown)
        markdown_to_docx(final_markdown, markdown_path, docx_path, title)
        generated.append((title, markdown_path))
        word_counts.append((index, count))

    combined_header = (
        "# ITA Task 3 图表题：26 题标准示范答案\n\n"
        "> 原图、六步英语示范、中文理解、发音与数字提示。\n\n"
        "> 这些是非唯一的高质量示范答案；请理解结构后用自己的语言练习。\n\n---\n\n"
    )
    combined_body = "\n\n---\n\n".join(path.read_text(encoding="utf-8").strip() for _, path in generated)
    atomic_write_text(COMBINED_MD, combined_header + combined_body + "\n")
    build_combined_pdf(generated)

    print(f"generated questions: {len(generated)}")
    print(f"individual Markdown: {len(list(INDIVIDUAL_DIR.glob('*.md')))}")
    print(f"individual DOCX: {len(list(INDIVIDUAL_DIR.glob('*.docx')))}")
    print(f"combined Markdown: {COMBINED_MD}")
    print(f"combined PDF: {COMBINED_PDF}")
    print("English word counts:", ", ".join(f"{index:02d}={count}" for index, count in word_counts))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只检查主稿题数和英语示范词数")
    args = parser.parse_args()
    master = MASTER_MD.read_text(encoding="utf-8")
    sections = split_master(master)
    if args.check:
        for (index, _, section), source in zip(sections, source_questions(), strict=True):
            validate_section(index, section, source)
            print(f"{index:02d}: {english_word_count(section)} words")
        return
    build()


if __name__ == "__main__":
    main()
