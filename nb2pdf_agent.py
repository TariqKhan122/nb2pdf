#!/usr/bin/env python3
"""
nb2pdf_agent.py — Jupyter Notebook to PDF AI Agent
Converts .ipynb files into professionally formatted PDF reports.
"""

import json
import sys
import os
import re
import base64
import argparse
import io
from datetime import datetime

# ReportLab imports
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Preformatted,
    Table, TableStyle, PageBreak, HRFlowable, Image,
    KeepTogether
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Pygments for syntax highlighting
from pygments import highlight
from pygments.lexers import PythonLexer, get_lexer_by_name
from pygments.formatters import HtmlFormatter

# Markdown
import markdown

# ─────────────────────────────────────────────
# COLOR PALETTE
# ─────────────────────────────────────────────
BRAND_BLUE    = colors.HexColor("#2563EB")
BRAND_DARK    = colors.HexColor("#1E293B")
BRAND_LIGHT   = colors.HexColor("#F1F5F9")
CODE_BG       = colors.HexColor("#1E1E2E")
CODE_FG       = colors.HexColor("#CDD6F4")
OUTPUT_BG     = colors.HexColor("#F0FDF4")
OUTPUT_BORDER = colors.HexColor("#86EFAC")
ERROR_BG      = colors.HexColor("#FFF1F2")
ERROR_BORDER  = colors.HexColor("#FDA4AF")
HEADING_COLOR = colors.HexColor("#1E293B")
MUTED         = colors.HexColor("#64748B")
WHITE         = colors.white


# ─────────────────────────────────────────────
# STYLE BUILDER
# ─────────────────────────────────────────────
def build_styles():
    base = getSampleStyleSheet()

    styles = {}

    styles["Title"] = ParagraphStyle(
        "Title",
        fontSize=28, leading=36,
        textColor=HEADING_COLOR,
        fontName="Helvetica-Bold",
        spaceAfter=6, alignment=TA_CENTER,
    )
    styles["Subtitle"] = ParagraphStyle(
        "Subtitle",
        fontSize=12, leading=16,
        textColor=MUTED,
        fontName="Helvetica",
        spaceAfter=4, alignment=TA_CENTER,
    )
    styles["H1"] = ParagraphStyle(
        "H1",
        fontSize=20, leading=26,
        textColor=BRAND_BLUE,
        fontName="Helvetica-Bold",
        spaceBefore=18, spaceAfter=8,
        borderPad=4,
    )
    styles["H2"] = ParagraphStyle(
        "H2",
        fontSize=16, leading=22,
        textColor=HEADING_COLOR,
        fontName="Helvetica-Bold",
        spaceBefore=14, spaceAfter=6,
    )
    styles["H3"] = ParagraphStyle(
        "H3",
        fontSize=13, leading=18,
        textColor=HEADING_COLOR,
        fontName="Helvetica-BoldOblique",
        spaceBefore=10, spaceAfter=4,
    )
    styles["Body"] = ParagraphStyle(
        "Body",
        fontSize=10.5, leading=16,
        textColor=BRAND_DARK,
        fontName="Helvetica",
        spaceAfter=6, alignment=TA_JUSTIFY,
    )
    styles["BulletItem"] = ParagraphStyle(
        "BulletItem",
        fontSize=10.5, leading=16,
        textColor=BRAND_DARK,
        fontName="Helvetica",
        spaceAfter=3,
        leftIndent=16, bulletIndent=4,
    )
    styles["Code"] = ParagraphStyle(
        "Code",
        fontSize=8.5, leading=13,
        textColor=CODE_FG,
        fontName="Courier",
        spaceAfter=0, spaceBefore=0,
        leftIndent=8, rightIndent=8,
        backColor=CODE_BG,
    )
    styles["CodeLabel"] = ParagraphStyle(
        "CodeLabel",
        fontSize=7.5, leading=10,
        textColor=colors.HexColor("#89B4FA"),
        fontName="Courier-Bold",
        spaceBefore=0, spaceAfter=0,
        leftIndent=8,
        backColor=colors.HexColor("#181825"),
    )
    styles["OutputText"] = ParagraphStyle(
        "OutputText",
        fontSize=8.5, leading=13,
        textColor=colors.HexColor("#166534"),
        fontName="Courier",
        leftIndent=8, rightIndent=8,
        spaceAfter=0,
    )
    styles["OutputLabel"] = ParagraphStyle(
        "OutputLabel",
        fontSize=7.5, leading=10,
        textColor=colors.HexColor("#166534"),
        fontName="Courier-Bold",
        leftIndent=8,
        backColor=OUTPUT_BG,
    )
    styles["ErrorText"] = ParagraphStyle(
        "ErrorText",
        fontSize=8.5, leading=13,
        textColor=colors.HexColor("#9F1239"),
        fontName="Courier",
        leftIndent=8, rightIndent=8,
    )
    styles["TOCEntry1"] = ParagraphStyle(
        "TOCEntry1",
        fontSize=11, leading=16,
        textColor=BRAND_BLUE,
        fontName="Helvetica-Bold",
        leftIndent=0,
    )
    styles["TOCEntry2"] = ParagraphStyle(
        "TOCEntry2",
        fontSize=10, leading=14,
        textColor=BRAND_DARK,
        fontName="Helvetica",
        leftIndent=16,
    )
    styles["CellNumber"] = ParagraphStyle(
        "CellNumber",
        fontSize=7, leading=9,
        textColor=MUTED,
        fontName="Helvetica",
        spaceAfter=2,
    )

    return styles


# ─────────────────────────────────────────────
# PAGE TEMPLATE (header + footer + page numbers)
# ─────────────────────────────────────────────
class PageDecorator:
    def __init__(self, title, author="nb2pdf Agent"):
        self.title = title
        self.author = author

    def __call__(self, canvas, doc):
        canvas.saveState()
        W, H = A4

        # ── Header bar ──
        canvas.setFillColor(BRAND_BLUE)
        canvas.rect(0, H - 28*mm, W, 28*mm, fill=1, stroke=0)
        canvas.setFillColor(WHITE)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(15*mm, H - 18*mm, self.title[:70])
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(W - 15*mm, H - 18*mm, self.author)

        # Thin accent line
        canvas.setFillColor(colors.HexColor("#93C5FD"))
        canvas.rect(0, H - 29.5*mm, W, 1.5*mm, fill=1, stroke=0)

        # ── Footer ──
        canvas.setFillColor(BRAND_LIGHT)
        canvas.rect(0, 0, W, 12*mm, fill=1, stroke=0)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(15*mm, 4*mm,
            f"Generated by nb2pdf Agent · {datetime.now().strftime('%B %d, %Y')}")
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawRightString(W - 15*mm, 4*mm, f"Page {doc.page}")

        canvas.restoreState()


# ─────────────────────────────────────────────
# NOTEBOOK PARSER
# ─────────────────────────────────────────────
class NotebookParser:
    def __init__(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            self.nb = json.load(f)
        self.cells = self.nb.get("cells", [])
        self.metadata = self.nb.get("metadata", {})
        self.kernel = (
            self.metadata.get("kernelspec", {}).get("display_name", "Python 3")
        )

    def get_notebook_title(self) -> str:
        """Try to find a title from the first markdown H1, else use filename."""
        for cell in self.cells:
            if cell.get("cell_type") == "markdown":
                src = "".join(cell.get("source", []))
                m = re.match(r"^#\s+(.+)", src.strip())
                if m:
                    return m.group(1).strip()
        return "Jupyter Notebook Report"

    def iter_cells(self):
        """Yield (index, cell_type, source_text, outputs) tuples."""
        for i, cell in enumerate(self.cells):
            cell_type = cell.get("cell_type", "raw")
            source = "".join(cell.get("source", []))
            outputs = cell.get("outputs", [])
            yield i + 1, cell_type, source, outputs


# ─────────────────────────────────────────────
# MARKDOWN → REPORTLAB FLOWABLES
# ─────────────────────────────────────────────
class MarkdownConverter:
    def __init__(self, styles):
        self.styles = styles

    def convert(self, md_text: str) -> list:
        """Convert markdown text to a list of ReportLab flowables."""
        flowables = []
        lines = md_text.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]

            # Headings
            if line.startswith("### "):
                text = self._inline(line[4:])
                flowables.append(Paragraph(text, self.styles["H3"]))
            elif line.startswith("## "):
                text = self._inline(line[3:])
                flowables.append(Paragraph(text, self.styles["H2"]))
            elif line.startswith("# "):
                text = self._inline(line[2:])
                flowables.append(Paragraph(text, self.styles["H1"]))

            # Unordered list
            elif re.match(r"^[\*\-\+]\s+", line):
                text = self._inline(re.sub(r"^[\*\-\+]\s+", "", line))
                flowables.append(Paragraph(f"• {text}", self.styles["BulletItem"]))

            # Ordered list
            elif re.match(r"^\d+\.\s+", line):
                text = self._inline(re.sub(r"^\d+\.\s+", "", line))
                num = re.match(r"^(\d+)\.", line).group(1)
                flowables.append(Paragraph(f"{num}. {text}", self.styles["BulletItem"]))

            # Horizontal rule
            elif re.match(r"^---+$", line.strip()):
                flowables.append(HRFlowable(width="100%", thickness=1,
                                             color=colors.HexColor("#E2E8F0"),
                                             spaceAfter=6, spaceBefore=6))

            # Blank line
            elif line.strip() == "":
                flowables.append(Spacer(1, 4))

            # Normal paragraph
            else:
                # Collect consecutive non-special lines
                para_lines = [line]
                while (i + 1 < len(lines) and
                       lines[i+1].strip() != "" and
                       not lines[i+1].startswith("#") and
                       not re.match(r"^[\*\-\+]\s+", lines[i+1]) and
                       not re.match(r"^\d+\.\s+", lines[i+1])):
                    i += 1
                    para_lines.append(lines[i])
                text = self._inline(" ".join(para_lines))
                if text.strip():
                    flowables.append(Paragraph(text, self.styles["Body"]))

            i += 1

        return flowables

    def _inline(self, text: str) -> str:
        """Handle inline markdown: bold, italic, code, links."""
        # Bold+italic
        text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<b><i>\1</i></b>", text)
        # Bold
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        text = re.sub(r"__(.+?)__", r"<b>\1</b>", text)
        # Italic
        text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
        text = re.sub(r"_(.+?)_", r"<i>\1</i>", text)
        # Inline code
        text = re.sub(r"`(.+?)`",
            r'<font name="Courier" color="#DB2777" backColor="#FDF2F8">\1</font>', text)
        # Links
        text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2"><u>\1</u></a>', text)
        # Escape XML special chars (except tags we just added)
        text = self._safe_xml(text)
        return text

    def _safe_xml(self, text: str) -> str:
        """Escape & but not inside tags."""
        # Only escape bare ampersands
        text = re.sub(r"&(?!amp;|lt;|gt;|quot;|#)", "&amp;", text)
        return text


# ─────────────────────────────────────────────
# CODE CELL RENDERER
# ─────────────────────────────────────────────
class CodeRenderer:
    def __init__(self, styles):
        self.styles = styles
        self.W = A4[0] - 3*cm  # usable width

    def render(self, source: str, cell_num: int) -> list:
        flowables = []

        # Label bar
        label = Paragraph(f"  In [{cell_num}]:", self.styles["CodeLabel"])

        # Code lines
        code_lines = []
        for line in source.split("\n"):
            safe = (line
                    .replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;"))
            code_lines.append(
                Paragraph(safe if safe else " ", self.styles["Code"])
            )

        inner = [label] + code_lines + [Spacer(1, 4)]

        # Wrap in a styled table for the background + left border
        data = [[inner]]
        t = Table(data, colWidths=[self.W])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), CODE_BG),
            ("LEFTPADDING",  (0,0), (-1,-1), 0),
            ("RIGHTPADDING", (0,0), (-1,-1), 8),
            ("TOPPADDING",   (0,0), (-1,-1), 0),
            ("BOTTOMPADDING",(0,0), (-1,-1), 6),
            ("LINEAFTER",  (0,0), (0,-1), 3, colors.HexColor("#89B4FA")),
            ("ROWBACKGROUNDS", (0,0), (-1,-1), [CODE_BG]),
        ]))
        flowables.append(KeepTogether([t, Spacer(1, 4)]))
        return flowables


# ─────────────────────────────────────────────
# OUTPUT RENDERER
# ─────────────────────────────────────────────
class OutputRenderer:
    def __init__(self, styles):
        self.styles = styles
        self.W = A4[0] - 3*cm

    def render(self, outputs: list, cell_num: int) -> list:
        if not outputs:
            return []
        flowables = []
        for out in outputs:
            otype = out.get("output_type", "")
            f = self._dispatch(otype, out, cell_num)
            flowables.extend(f)
        return flowables

    def _dispatch(self, otype, out, cell_num):
        if otype in ("stream",):
            return self._stream(out, cell_num)
        elif otype in ("display_data", "execute_result"):
            return self._rich(out, cell_num)
        elif otype == "error":
            return self._error(out, cell_num)
        return []

    def _stream(self, out, cell_num):
        text = "".join(out.get("text", []))
        return self._text_block(text, cell_num, is_error=False)

    def _rich(self, out, cell_num):
        data = out.get("data", {})
        flowables = []
        # Image first
        for mime in ("image/png", "image/jpeg", "image/svg+xml"):
            if mime in data:
                img_data = data[mime]
                if isinstance(img_data, list):
                    img_data = "".join(img_data)
                try:
                    img_bytes = base64.b64decode(img_data)
                    img_buf = io.BytesIO(img_bytes)
                    img = Image(img_buf, width=14*cm)
                    img.hAlign = "LEFT"
                    flowables.append(Spacer(1, 4))
                    flowables.append(img)
                    flowables.append(Spacer(1, 6))
                    return flowables
                except Exception:
                    pass
        # Text/plain fallback
        if "text/plain" in data:
            text = "".join(data["text/plain"])
            flowables.extend(self._text_block(text, cell_num, is_error=False))
        return flowables

    def _error(self, out, cell_num):
        ename = out.get("ename", "Error")
        evalue = out.get("evalue", "")
        tb_lines = out.get("traceback", [])
        # Strip ANSI color codes
        ansi_escape = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
        clean_tb = "\n".join(
            ansi_escape.sub("", line) for line in tb_lines
        )
        text = f"{ename}: {evalue}\n\n{clean_tb}"
        return self._text_block(text, cell_num, is_error=True)

    def _text_block(self, text: str, cell_num: int, is_error: bool) -> list:
        bg = ERROR_BG if is_error else OUTPUT_BG
        border = ERROR_BORDER if is_error else OUTPUT_BORDER
        label_color = "#9F1239" if is_error else "#166534"
        prefix = f"  Err [{cell_num}]:" if is_error else f"  Out [{cell_num}]:"
        style = self.styles["ErrorText"] if is_error else self.styles["OutputText"]

        label_style = ParagraphStyle(
            "DynLabel",
            fontSize=7.5, leading=10,
            textColor=colors.HexColor(label_color),
            fontName="Courier-Bold",
            leftIndent=8,
            backColor=bg,
        )

        label = Paragraph(prefix, label_style)
        lines = []
        for line in text.split("\n")[:80]:  # cap at 80 lines
            safe = (line
                    .replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;"))
            lines.append(Paragraph(safe if safe else " ", style))

        inner = [label] + lines + [Spacer(1, 4)]
        data = [[inner]]
        t = Table(data, colWidths=[self.W])
        t.setStyle(TableStyle([
            ("BACKGROUND",   (0,0), (-1,-1), bg),
            ("LEFTPADDING",  (0,0), (-1,-1), 0),
            ("RIGHTPADDING", (0,0), (-1,-1), 8),
            ("TOPPADDING",   (0,0), (-1,-1), 0),
            ("BOTTOMPADDING",(0,0), (-1,-1), 6),
            ("LINEAFTER",    (0,0), (0,-1), 3, border),
        ]))
        return [KeepTogether([t, Spacer(1, 6)])]


# ─────────────────────────────────────────────
# MAIN AGENT
# ─────────────────────────────────────────────
class NB2PDFAgent:
    def __init__(self, nb_path: str, output_path: str | None = None):
        self.nb_path = nb_path
        self.output_path = output_path or self._default_output(nb_path)
        self.parser = NotebookParser(nb_path)
        self.styles = build_styles()
        self.md_conv = MarkdownConverter(self.styles)
        self.code_rend = CodeRenderer(self.styles)
        self.out_rend = OutputRenderer(self.styles)
        self.story = []
        self.headings = []  # for TOC

    def _default_output(self, path: str) -> str:
        base = os.path.splitext(path)[0]
        return base + "_report.pdf"

    def run(self):
        print(f"📖  Parsing notebook: {self.nb_path}")
        title = self.parser.get_notebook_title()
        nb_name = os.path.basename(self.nb_path)
        kernel = self.parser.kernel

        # ── Cover page ──
        self._cover(title, nb_name, kernel)

        # ── Table of Contents placeholder ──
        self.story.append(PageBreak())
        self.story.append(Paragraph("Table of Contents", self.styles["H1"]))
        self.story.append(Spacer(1, 8))
        toc = TableOfContents()
        toc.levelStyles = [self.styles["TOCEntry1"], self.styles["TOCEntry2"]]
        self.story.append(toc)
        self.story.append(PageBreak())

        # ── Cells ──
        print("⚙️   Processing cells...")
        cell_count = {"markdown": 0, "code": 0}
        for idx, cell_type, source, outputs in self.parser.iter_cells():
            if not source.strip():
                continue
            if cell_type == "markdown":
                cell_count["markdown"] += 1
                self._render_markdown(source)
            elif cell_type == "code":
                cell_count["code"] += 1
                self._render_code(source, idx)
                self._render_outputs(outputs, idx)

        # ── Build PDF ──
        print(f"📄  Building PDF → {self.output_path}")
        decorator = PageDecorator(title)
        doc = SimpleDocTemplate(
            self.output_path,
            pagesize=A4,
            leftMargin=1.5*cm, rightMargin=1.5*cm,
            topMargin=3.2*cm, bottomMargin=2*cm,
            title=title,
            author="nb2pdf Agent",
        )
        doc.multiBuild(self.story, onFirstPage=decorator, onLaterPages=decorator)

        print(f"\n✅  Done!")
        print(f"   Markdown cells : {cell_count['markdown']}")
        print(f"   Code cells     : {cell_count['code']}")
        print(f"   Output PDF     : {self.output_path}")

    def _cover(self, title, nb_name, kernel):
        W, H = A4
        self.story.append(Spacer(1, 4*cm))
        self.story.append(Paragraph(title, self.styles["Title"]))
        self.story.append(Spacer(1, 6))
        self.story.append(Paragraph(f"Source: {nb_name}", self.styles["Subtitle"]))
        self.story.append(Paragraph(f"Kernel: {kernel}", self.styles["Subtitle"]))
        self.story.append(Paragraph(
            f"Generated on {datetime.now().strftime('%A, %B %d, %Y at %H:%M')}",
            self.styles["Subtitle"]
        ))
        self.story.append(Spacer(1, 1*cm))
        self.story.append(HRFlowable(
            width="60%", thickness=3, color=BRAND_BLUE,
            spaceAfter=8, spaceBefore=8, hAlign="CENTER"
        ))
        self.story.append(PageBreak())

    def _render_markdown(self, source: str):
        flowables = self.md_conv.convert(source)
        self.story.extend(flowables)

    def _render_code(self, source: str, cell_num: int):
        self.story.append(Spacer(1, 6))
        flowables = self.code_rend.render(source, cell_num)
        self.story.extend(flowables)

    def _render_outputs(self, outputs: list, cell_num: int):
        if not outputs:
            return
        flowables = self.out_rend.render(outputs, cell_num)
        self.story.extend(flowables)


# ─────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="📓 nb2pdf — Convert Jupyter Notebooks to PDF reports",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  uv run nb2pdf_agent.py notebook.ipynb
  uv run nb2pdf_agent.py notebook.ipynb --output my_report.pdf
        """
    )
    parser.add_argument("notebook", help="Path to the .ipynb file")
    parser.add_argument(
        "--output", "-o",
        help="Output PDF path (default: <notebook_name>_report.pdf)",
        default=None
    )
    args = parser.parse_args()

    if not os.path.exists(args.notebook):
        print(f"❌  File not found: {args.notebook}", file=sys.stderr)
        sys.exit(1)
    if not args.notebook.endswith(".ipynb"):
        print(f"⚠️   Warning: file does not end with .ipynb", file=sys.stderr)

    agent = NB2PDFAgent(args.notebook, args.output)
    agent.run()


if __name__ == "__main__":
    main()