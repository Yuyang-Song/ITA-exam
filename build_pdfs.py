#!/usr/bin/env python3
"""从两份 Markdown 源文件生成 ITA/TA 分册与合订本 PDF。"""

from __future__ import annotations

import argparse
import html
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    HRFlowable,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents


ROOT = Path(__file__).resolve().parent
ITA_MD = ROOT / "ITA-zero-to-pass-guide.zh.md"
TA_MD = ROOT / "TA-expression-bank.zh.md"

INK = colors.HexColor("#172A3A")
BLUE = colors.HexColor("#185FA5")
DEEP_BLUE = colors.HexColor("#123B5D")
TEAL = colors.HexColor("#0B7A75")
RED = colors.HexColor("#A33A32")
PALE_BLUE = colors.HexColor("#EDF5FB")
PALE_TEAL = colors.HexColor("#ECF7F5")
PALE_GOLD = colors.HexColor("#FFF7E6")
PALE_GRAY = colors.HexColor("#F5F7F9")
MID_GRAY = colors.HexColor("#6B7785")
LINE = colors.HexColor("#C9D4DE")

PAGE_W, PAGE_H = A4
LEFT = 18 * mm
RIGHT = 18 * mm
TOP = 19 * mm
BOTTOM = 17 * mm
CONTENT_W = PAGE_W - LEFT - RIGHT


pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
FONT = "STSong-Light"
FALLBACK_FONT = "GuideFallbackSans"
FALLBACK_CANDIDATES = (
    ROOT / "assets" / "DejaVuSans.ttf",
    Path("/usr/local/lib/python3.12/dist-packages/matplotlib/mpl-data/fonts/ttf/DejaVuSans.ttf"),
    Path("/minconda3/envs/yuyang-sql/lib/fonts/DejaVuSans.ttf"),
    Path("/minconda3/pkgs/openjdk-17.0.14-h1c92337_0/lib/fonts/DejaVuSans.ttf"),
)
for fallback_path in FALLBACK_CANDIDATES:
    if fallback_path.exists():
        pdfmetrics.registerFont(TTFont(FALLBACK_FONT, str(fallback_path)))
        break
else:
    raise FileNotFoundError(
        "找不到 DejaVuSans.ttf；IPA 和符号无法安全渲染。请将字体放到 assets/DejaVuSans.ttf。"
    )


def escape_pdf_text(value: str) -> str:
    """转义文字，并为 CID 字体缺失的 IPA/符号添加本地字体回退。"""
    escaped = html.escape(value.replace("’", "'"))
    if not FALLBACK_FONT:
        return escaped
    return re.sub(
        r"([·…ðɪθ✓←↑→↗↘≠─│┌┐└┘]+)",
        rf'<font name="{FALLBACK_FONT}">\1</font>',
        escaped,
    )


def make_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "body": ParagraphStyle(
            "BodyZH",
            parent=base["BodyText"],
            fontName=FONT,
            fontSize=9.4,
            leading=14.2,
            textColor=INK,
            spaceAfter=5,
            allowWidows=0,
            allowOrphans=0,
        ),
        "small": ParagraphStyle(
            "SmallZH",
            fontName=FONT,
            fontSize=8,
            leading=11.5,
            textColor=MID_GRAY,
        ),
        "cover_title": ParagraphStyle(
            "CoverTitle",
            fontName=FONT,
            fontSize=25,
            leading=34,
            alignment=TA_CENTER,
            textColor=DEEP_BLUE,
        ),
        "cover_subtitle": ParagraphStyle(
            "CoverSubtitle",
            fontName=FONT,
            fontSize=11,
            leading=17,
            alignment=TA_CENTER,
            textColor=MID_GRAY,
        ),
        "part": ParagraphStyle(
            "Part",
            fontName=FONT,
            fontSize=25,
            leading=34,
            alignment=TA_CENTER,
            textColor=DEEP_BLUE,
            spaceAfter=16,
        ),
        "h1": ParagraphStyle(
            "H1ZH",
            fontName=FONT,
            fontSize=19,
            leading=25,
            textColor=DEEP_BLUE,
            spaceBefore=14,
            spaceAfter=11,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "H2ZH",
            fontName=FONT,
            fontSize=15,
            leading=21,
            textColor=BLUE,
            spaceBefore=13,
            spaceAfter=8,
            keepWithNext=True,
        ),
        "h3": ParagraphStyle(
            "H3ZH",
            fontName=FONT,
            fontSize=12.2,
            leading=17,
            textColor=TEAL,
            spaceBefore=10,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "h4": ParagraphStyle(
            "H4ZH",
            fontName=FONT,
            fontSize=10.5,
            leading=15,
            textColor=RED,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "bullet": ParagraphStyle(
            "BulletZH",
            fontName=FONT,
            fontSize=9.2,
            leading=13.8,
            textColor=INK,
            leftIndent=13,
            firstLineIndent=0,
            bulletIndent=1,
            spaceAfter=3,
        ),
        "bullet_nested": ParagraphStyle(
            "NestedBulletZH",
            fontName=FONT,
            fontSize=9.2,
            leading=13.8,
            textColor=INK,
            leftIndent=27,
            firstLineIndent=0,
            bulletIndent=15,
            spaceAfter=3,
        ),
        "number": ParagraphStyle(
            "NumberZH",
            fontName=FONT,
            fontSize=9.2,
            leading=13.8,
            textColor=INK,
            leftIndent=18,
            firstLineIndent=0,
            bulletIndent=0,
            spaceAfter=3,
        ),
        "quote": ParagraphStyle(
            "QuoteZH",
            fontName=FONT,
            fontSize=9,
            leading=13.8,
            textColor=DEEP_BLUE,
            leftIndent=11,
            rightIndent=7,
            borderColor=BLUE,
            borderWidth=0,
            borderPadding=(6, 8, 6, 10),
            backColor=PALE_BLUE,
            spaceBefore=5,
            spaceAfter=7,
        ),
        "code": ParagraphStyle(
            "CodeZH",
            fontName=FONT,
            fontSize=8.1,
            leading=11.2,
            textColor=colors.HexColor("#263746"),
            leftIndent=7,
            rightIndent=7,
            borderPadding=7,
            backColor=PALE_GRAY,
            spaceBefore=4,
            spaceAfter=7,
        ),
        "table": ParagraphStyle(
            "TableZH",
            fontName=FONT,
            fontSize=7.5,
            leading=10.5,
            textColor=INK,
        ),
        "table_header": ParagraphStyle(
            "TableHeaderZH",
            fontName=FONT,
            fontSize=7.7,
            leading=10.8,
            textColor=colors.white,
        ),
    }


STYLES = make_styles()


def inline_markup(text: str) -> str:
    """处理本讲义用到的少量 Markdown 行内语法。"""
    token_re = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\[[^]]+\]\([^)]+\))")
    out: list[str] = []
    pos = 0
    for match in token_re.finditer(text):
        out.append(escape_pdf_text(text[pos : match.start()]))
        token = match.group(0)
        if token.startswith("`"):
            out.append(f'<font color="#8A2D2A">{escape_pdf_text(token[1:-1])}</font>')
        elif token.startswith("**"):
            out.append(f"<b>{escape_pdf_text(token[2:-2])}</b>")
        else:
            label, url = re.match(r"\[([^]]+)\]\(([^)]+)\)", token).groups()
            safe_url = html.escape(url, quote=True)
            out.append(f'<link href="{safe_url}" color="#185FA5">{escape_pdf_text(label)}</link>')
        pos = match.end()
    out.append(escape_pdf_text(text[pos:]))
    return "".join(out)


def split_table_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_table_rule(line: str) -> bool:
    cells = split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


class PartDivider(Flowable):
    def __init__(self, title: str, subtitle: str):
        super().__init__()
        self.title = title
        self.subtitle = subtitle
        self.width = CONTENT_W
        self.height = PAGE_H - TOP - BOTTOM

    def draw(self) -> None:
        canvas = self.canv
        canvas.saveState()
        canvas.setFillColor(PALE_BLUE)
        canvas.roundRect(0, self.height * 0.42, self.width, 58 * mm, 5 * mm, fill=1, stroke=0)
        canvas.setFillColor(DEEP_BLUE)
        canvas.setFont(FONT, 23)
        canvas.drawCentredString(self.width / 2, self.height * 0.42 + 36 * mm, self.title)
        canvas.setFillColor(MID_GRAY)
        canvas.setFont(FONT, 10)
        canvas.drawCentredString(self.width / 2, self.height * 0.42 + 23 * mm, self.subtitle)
        canvas.restoreState()


class GuideDocTemplate(BaseDocTemplate):
    def __init__(self, filename: str, *, guide_title: str, guide_subtitle: str, **kwargs):
        super().__init__(filename, **kwargs)
        self.guide_title = guide_title
        self.guide_subtitle = guide_subtitle
        self._bookmark_counter = 0

        frame = Frame(
            LEFT,
            BOTTOM,
            CONTENT_W,
            PAGE_H - TOP - BOTTOM,
            id="body",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        cover_frame = Frame(
            LEFT,
            BOTTOM,
            CONTENT_W,
            PAGE_H - BOTTOM - 12 * mm,
            id="cover",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(
            [
                PageTemplate(id="Cover", frames=[cover_frame]),
                PageTemplate(id="Body", frames=[frame], onPage=self._draw_page),
            ]
        )

    def beforeDocument(self) -> None:
        """多遍生成目录时，每一遍都使用相同的书签编号。"""
        self._bookmark_counter = 0

    def _draw_page(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.45)
        canvas.line(LEFT, PAGE_H - 12 * mm, PAGE_W - RIGHT, PAGE_H - 12 * mm)
        canvas.line(LEFT, 11 * mm, PAGE_W - RIGHT, 11 * mm)
        canvas.setFont(FONT, 7.3)
        canvas.setFillColor(MID_GRAY)
        canvas.drawString(LEFT, PAGE_H - 9.4 * mm, self.guide_title[:42])
        canvas.drawRightString(PAGE_W - RIGHT, 7.2 * mm, f"第 {doc.page} 页")
        canvas.restoreState()

    def afterFlowable(self, flowable) -> None:
        if not isinstance(flowable, Paragraph):
            return
        level = getattr(flowable, "outline_level", None)
        if level is None:
            return
        text = flowable.getPlainText()
        self._bookmark_counter += 1
        key = f"h-{self._bookmark_counter}"
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
        toc_level = getattr(flowable, "toc_level", None)
        if toc_level is not None:
            self.notify("TOCEntry", (toc_level, text, self.page, key))


def heading(text: str, level: int) -> Paragraph:
    p = Paragraph(inline_markup(text), STYLES[f"h{min(level, 4)}"])
    # 源文件的一级标题用于封面，正文通常从二级标题开始；因此 H2 是书签根级。
    p.outline_level = min(max(level - 2, 0), 2)
    # 纸面目录只列到 H3；H4 仍保留在 PDF 侧边栏书签中。
    p.toc_level = p.outline_level if level <= 3 else None
    return p


def markdown_table(rows: list[list[str]]) -> Table:
    col_count = max(len(row) for row in rows)
    normalized = [row + [""] * (col_count - len(row)) for row in rows]
    data = []
    for r_idx, row in enumerate(normalized):
        style = STYLES["table_header"] if r_idx == 0 else STYLES["table"]
        data.append([Paragraph(inline_markup(cell), style) for cell in row])

    width_profiles = {
        2: (0.34, 0.66),
        3: (0.27, 0.34, 0.39),
        4: (0.18, 0.18, 0.24, 0.40),
        5: (0.15, 0.2125, 0.2125, 0.2125, 0.2125),
    }
    profile = width_profiles.get(col_count, tuple([1 / col_count] * col_count))
    widths = [CONTENT_W * ratio for ratio in profile]
    table = Table(
        data,
        colWidths=widths,
        repeatRows=1,
        hAlign="LEFT",
        splitInRow=1,
    )
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), DEEP_BLUE),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for idx in range(1, len(data)):
        commands.append(("BACKGROUND", (0, idx), (-1, idx), colors.white if idx % 2 else PALE_BLUE))
    table.setStyle(TableStyle(commands))
    return table


def code_box(lines: list[str]) -> Flowable:
    # CID 中文字体对不换行空格的支持不稳定；普通空格可正确显示并允许长句换行。
    rendered = "<br/>".join(escape_pdf_text(line) or " " for line in lines)
    return Paragraph(rendered, STYLES["code"])


def markdown_to_flowables(text: str, *, skip_title: bool = True) -> list[Flowable]:
    lines = text.splitlines()
    story: list[Flowable] = []
    paragraph_lines: list[str] = []
    code_lines: list[str] | None = None
    first_h1_skipped = False
    i = 0

    def flush_paragraph() -> None:
        if paragraph_lines:
            joined = " ".join(part.strip() for part in paragraph_lines)
            story.append(Paragraph(inline_markup(joined), STYLES["body"]))
            paragraph_lines.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if code_lines is not None:
            if stripped.startswith("```"):
                story.append(code_box(code_lines))
                code_lines = None
            else:
                code_lines.append(line.rstrip())
            i += 1
            continue

        if stripped.startswith("```"):
            flush_paragraph()
            code_lines = []
            i += 1
            continue

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if match:
            flush_paragraph()
            level = len(match.group(1))
            title = match.group(2).strip()
            if level == 1 and skip_title and not first_h1_skipped:
                first_h1_skipped = True
            else:
                if level == 2:
                    story.append(CondPageBreak(55 * mm))
                story.append(heading(title, level))
            i += 1
            continue

        if i + 1 < len(lines) and "|" in stripped and is_table_rule(lines[i + 1].strip()):
            flush_paragraph()
            rows = [split_table_row(stripped)]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(split_table_row(lines[i]))
                i += 1
            story.extend([markdown_table(rows), Spacer(1, 6)])
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            story.append(Paragraph(inline_markup(" ".join(quote_lines)), STYLES["quote"]))
            continue

        bullet = re.match(r"^[-*]\s+(.+)$", stripped)
        if bullet:
            flush_paragraph()
            leading_spaces = len(line) - len(line.lstrip())
            bullet_style = STYLES["bullet_nested"] if leading_spaces else STYLES["bullet"]
            story.append(Paragraph(inline_markup(bullet.group(1)), bullet_style, bulletText="•"))
            i += 1
            continue

        numbered = re.match(r"^(\d+)\.\s+(.+)$", stripped)
        if numbered:
            flush_paragraph()
            story.append(
                Paragraph(
                    inline_markup(numbered.group(2)),
                    STYLES["number"],
                    bulletText=f"{numbered.group(1)}.",
                )
            )
            i += 1
            continue

        if re.fullmatch(r"-{3,}", stripped):
            flush_paragraph()
            story.extend([Spacer(1, 4), HRFlowable(width="100%", color=LINE, thickness=0.5), Spacer(1, 5)])
            i += 1
            continue

        paragraph_lines.append(stripped)
        i += 1

    flush_paragraph()
    if code_lines is not None:
        story.append(code_box(code_lines))
    return story


def source_title(text: str) -> str:
    match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else "UT Austin ITA / TA 学习资料"


def source_version(texts: Iterable[str]) -> str:
    for text in texts:
        match = re.search(r"版本[：:]\s*([^\n<]+)", text)
        if match:
            return match.group(1).strip()
    return date.today().isoformat()


def cover_story(title: str, subtitle: str, version: str) -> list[Flowable]:
    notice = (
        "本资料是面向中文母语学习者的非官方学习讲义。考试政策可能变化；"
        "涉及考试安排、资格、费用或学校政策时，请以 UT Austin 官方页面、院系通知和预约邮件为准。"
    )
    return [
        Spacer(1, 45 * mm),
        Paragraph(inline_markup(title), STYLES["cover_title"]),
        Spacer(1, 8 * mm),
        HRFlowable(width="38%", color=TEAL, thickness=1.6, hAlign="CENTER"),
        Spacer(1, 7 * mm),
        Paragraph(inline_markup(subtitle), STYLES["cover_subtitle"]),
        Spacer(1, 22 * mm),
        Table(
            [[Paragraph(inline_markup(notice), STYLES["body"])], [Paragraph(f"内容版本：{html.escape(version)}", STYLES["small"])]],
            colWidths=[CONTENT_W * 0.84],
            hAlign="CENTER",
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), PALE_GOLD),
                    ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#E4BE69")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ]
            ),
        ),
        Spacer(1, 25 * mm),
        Paragraph("Markdown 源文件驱动 · 可检索文字 · PDF 书签导航", STYLES["cover_subtitle"]),
        NextPageTemplate("Body"),
        PageBreak(),
    ]


def toc_story() -> list[Flowable]:
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle("TOC1", fontName=FONT, fontSize=10.2, leading=15, textColor=DEEP_BLUE, leftIndent=0, firstLineIndent=0, spaceBefore=3),
        ParagraphStyle("TOC2", fontName=FONT, fontSize=8.8, leading=12.5, textColor=BLUE, leftIndent=13, firstLineIndent=0),
        ParagraphStyle("TOC3", fontName=FONT, fontSize=7.8, leading=11, textColor=MID_GRAY, leftIndent=26, firstLineIndent=0),
    ]
    return [Paragraph("目录", STYLES["h1"]), Paragraph("点击目录项或使用 PDF 侧边栏书签跳转。", STYLES["small"]), Spacer(1, 5), toc, PageBreak()]


@dataclass(frozen=True)
class BookSpec:
    output: Path
    title: str
    subtitle: str
    sources: tuple[Path, ...]


def build_book(spec: BookSpec) -> None:
    texts = [path.read_text(encoding="utf-8") for path in spec.sources]
    version = source_version(texts)
    story: list[Flowable] = cover_story(spec.title, spec.subtitle, version)
    story.extend(toc_story())

    for idx, (path, text) in enumerate(zip(spec.sources, texts)):
        if len(spec.sources) > 1:
            if idx:
                story.append(PageBreak())
            story.extend(
                [
                    PartDivider(f"第{'一' if idx == 0 else '二'}册", source_title(text)),
                    PageBreak(),
                ]
            )
        story.extend(markdown_to_flowables(text, skip_title=True))

    fd, tmp_name = tempfile.mkstemp(prefix=f".{spec.output.name}.", suffix=".tmp", dir=spec.output.parent)
    os.close(fd)
    try:
        doc = GuideDocTemplate(
            tmp_name,
            guide_title=spec.title,
            guide_subtitle=spec.subtitle,
            pagesize=A4,
            leftMargin=LEFT,
            rightMargin=RIGHT,
            topMargin=TOP,
            bottomMargin=BOTTOM,
            title=spec.title,
            author="ITA-resources learning guide",
            subject="UT Austin ITA preparation and TA classroom English",
        )
        doc.multiBuild(story)
        os.replace(tmp_name, spec.output)
        os.chmod(spec.output, 0o644)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def specs() -> list[BookSpec]:
    return [
        BookSpec(
            ROOT / "ITA-zero-to-pass-guide.zh.pdf",
            "UT Austin ITA Screening 零基础备考讲义",
            "四项任务拆解 · 即兴回答框架 · 练习题与自评工具",
            (ITA_MD,),
        ),
        BookSpec(
            ROOT / "TA-expression-bank.zh.pdf",
            "TA 常用英语表达与课堂沟通手册",
            "中英场景表达 · 教学话术 · 风险边界 · 演讲与发音",
            (TA_MD,),
        ),
        BookSpec(
            ROOT / "ITA-and-TA-complete-guide.zh.pdf",
            "UT Austin ITA 备考与 TA 英语完整合订本",
            "从通过 ITA 到真正带课：零基础中文学习者的一站式手册",
            (ITA_MD, TA_MD),
        ),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=("ita", "ta", "complete", "all"), default="all")
    args = parser.parse_args()
    all_specs = specs()
    if args.only != "all":
        spec = all_specs[{"ita": 0, "ta": 1, "complete": 2}[args.only]]
        build_book(spec)
        print(f"generated: {spec.output}")
        return

    # 三本先全部构建到同一暂存目录；只有都成功后才一起替换正式文件。
    with tempfile.TemporaryDirectory(prefix=".pdf-build-", dir=ROOT) as stage_dir:
        stage_root = Path(stage_dir)
        staged: list[tuple[Path, Path]] = []
        for spec in all_specs:
            stage_output = stage_root / spec.output.name
            stage_spec = BookSpec(stage_output, spec.title, spec.subtitle, spec.sources)
            build_book(stage_spec)
            staged.append((stage_output, spec.output))
        for stage_output, final_output in staged:
            os.replace(stage_output, final_output)
            os.chmod(final_output, 0o644)
            print(f"generated: {final_output}")


if __name__ == "__main__":
    main()
