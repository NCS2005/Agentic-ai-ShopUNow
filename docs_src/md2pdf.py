"""Minimal Markdown -> PDF renderer (reportlab) for the project documents.

Supports: # headings, paragraphs with **bold**, *italic*, `code`, bullet/numbered/checkbox lists, pipe tables,
fenced code blocks, images ![alt](path), > quotes, ---, <!-- pagebreak -->, <!-- include: relative/path.md -->.
Usage: python docs_src/md2pdf.py input.md output.pdf "Document title"
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

FONT, BOLD, MONO = "Helvetica", "Helvetica-Bold", "Courier"
for d in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts"):
    try:
        if Path(d, "DejaVuSans.ttf").exists():
            pdfmetrics.registerFont(TTFont("DV", str(Path(d, "DejaVuSans.ttf"))))
            pdfmetrics.registerFont(TTFont("DVB", str(Path(d, "DejaVuSans-Bold.ttf"))))
            pdfmetrics.registerFont(TTFont("DVM", str(Path(d, "DejaVuSansMono.ttf"))))
            pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
            FONT, BOLD, MONO = "DV", "DVB", "DVM"
            break
    except Exception:
        pass

INK = colors.HexColor("#1F2A37")
ACCENT = colors.HexColor("#2F5DA8")
ss = getSampleStyleSheet()
S = {
    "body": ParagraphStyle("body", fontName=FONT, fontSize=9.6, leading=13.2, textColor=INK, spaceAfter=5, alignment=TA_LEFT),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=17, leading=21, textColor=ACCENT, spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName=BOLD, fontSize=13.2, leading=16.5, textColor=ACCENT, spaceBefore=10, spaceAfter=5),
    "h3": ParagraphStyle("h3", fontName=BOLD, fontSize=11, leading=14, textColor=INK, spaceBefore=8, spaceAfter=4),
    "h4": ParagraphStyle("h4", fontName=BOLD, fontSize=10, leading=13, textColor=INK, spaceBefore=6, spaceAfter=3),
    "cell": ParagraphStyle("cell", fontName=FONT, fontSize=7.9, leading=10, textColor=INK),
    "cellh": ParagraphStyle("cellh", fontName=BOLD, fontSize=7.9, leading=10, textColor=colors.white),
    "code": ParagraphStyle("code", fontName=MONO, fontSize=7.6, leading=9.6, textColor=INK, backColor=colors.HexColor("#F3F5F8"),
                           borderPadding=4, spaceBefore=3, spaceAfter=7, leftIndent=4),
    "quote": ParagraphStyle("quote", fontName=FONT, fontSize=9.3, leading=12.5, textColor=colors.HexColor("#40506A"),
                            leftIndent=10, borderPadding=(2, 2, 2, 6), backColor=colors.HexColor("#EEF3FB"), spaceAfter=6),
}


def inline(t: str) -> str:
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"`([^`]+)`", lambda m: f'<font face="{MONO}" color="#7A2E0E">{m.group(1)}</font>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<i>\1</i>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<link href="\2" color="#2F5DA8">\1</link>', t)
    return t


def expand_includes(text: str, base: Path) -> str:
    def rep(m):
        p = (base / m.group(1).strip()).resolve()
        if not p.exists():
            return f"*(missing include {m.group(1)})*"
        inner = expand_includes(p.read_text(encoding="utf-8"), p.parent)
        return re.sub(r"^(#{1,2}) ", lambda h: "#" * min(len(h.group(1)) + 2, 4) + " ", inner, flags=re.M)
    return re.sub(r"<!--\s*include:\s*(.+?)\s*-->", rep, text)


def table(rows, width):
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    def longest_word(c):
        return max((len(w) for w in re.split(r"[\s/]+", c)), default=1)
    lens = [max(max(min(len(r[i]), 60) for r in rows), 2.4 * max(min(longest_word(r[i]), 22) for r in rows)) + 3
            for i in range(ncol)]
    tot = sum(lens)
    cw = [width * l / tot for l in lens]
    data = [[Paragraph(inline(c), S["cellh" if i == 0 else "cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), ACCENT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9D2E0")),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F8FB")]),
                           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                           ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return t


def build(md_path: Path, pdf_path: Path, title: str):
    text = expand_includes(md_path.read_text(encoding="utf-8"), md_path.parent)
    width = A4[0] - 36 * mm
    flow, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                buf.append(lines[j]); j += 1
            flow.append(Preformatted("\n".join(buf), S["code"], maxLineLength=118))
            i = j + 1; continue
        if s == "<!-- pagebreak -->":
            flow.append(PageBreak()); i += 1; continue
        if s.startswith("<!--"):
            i += 1; continue
        m = re.match(r"^(#{1,4})\s+(.*)", s)
        if m:
            flow.append(Paragraph(inline(m.group(2)), S[f"h{len(m.group(1))}"])); i += 1; continue
        m = re.match(r"^!\[(.*?)\]\((.+?)\)", s)
        if m:
            p = (md_path.parent / m.group(2)).resolve()
            if p.exists():
                from reportlab.lib.utils import ImageReader
                iw, ih = ImageReader(str(p)).getSize()
                w = width
                h = w * ih / iw
                if h > 200 * mm:
                    h = 200 * mm; w = h * iw / ih
                flow.append(Image(str(p), width=w, height=h)); flow.append(Spacer(1, 4))
            i += 1; continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            flow.append(table(rows, width)); flow.append(Spacer(1, 6)); continue
        if s in ("---", "***"):
            flow.append(Spacer(1, 6)); i += 1; continue
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip()); i += 1
            flow.append(Paragraph(inline(" ".join(buf)), S["quote"])); continue
        m = re.match(r"^(\s*)([-*]|\d+[.)])\s+(.*)", ln)
        if m:
            indent = len(m.group(1)) // 2
            body = m.group(3)
            cb = re.match(r"^\[( |x)\]\s+(.*)", body)
            bullet = ("\u2610" if cb.group(1) == " " else "\u2611") if cb else ("\u2022" if m.group(2) in "-*" else m.group(2))
            body = cb.group(2) if cb else body
            j = i + 1
            while j < len(lines) and lines[j].startswith("  ") and lines[j].strip() and not re.match(r"^\s*([-*]|\d+[.)])\s", lines[j]):
                body += " " + lines[j].strip(); j += 1
            st = ParagraphStyle("li", parent=S["body"], leftIndent=12 + 12 * indent, bulletIndent=2 + 12 * indent, spaceAfter=2.5)
            flow.append(Paragraph(inline(body), st, bulletText=bullet)); i = j; continue
        if not s:
            i += 1; continue
        buf = [s]
        j = i + 1
        while j < len(lines) and lines[j].strip() and not re.match(r"^(#|\||```|!\[|>|\s*([-*]|\d+[.)])\s|<!--)", lines[j].strip()):
            buf.append(lines[j].strip()); j += 1
        flow.append(Paragraph(inline(" ".join(buf)), S["body"])); i = j

    def deco(c, d):
        c.saveState(); c.setFont(FONT, 7.5); c.setFillColor(colors.HexColor("#6B7280"))
        c.drawString(18 * mm, 10 * mm, f"{title}  -  ShopUNow (fictional) - Analytics Vidhya Agentic AI Pioneer capstone")
        c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"page {d.page}"); c.restoreState()

    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=17 * mm, title=title, author="Nagarjuna Chaitanya Sandeep")
    doc.build(flow, onFirstPage=deco, onLaterPages=deco)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "Document")
