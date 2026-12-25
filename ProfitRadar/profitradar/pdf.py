"""Paginated A4 report with embedded Latin and Cyrillic fonts."""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (LongTable, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from .document import Cell, Number, Section
from .i18n import InputError

NAVY = colors.HexColor("#152940")
TEAL = colors.HexColor("#08776B")
PALE = colors.HexColor("#EFF5F8")
PAGE = landscape(A4)
WIDTH = PAGE[0] - 84


def register_fonts() -> None:
    for directory, regular, bold in [
        ("/System/Library/Fonts/Supplemental", "Arial.ttf", "Arial Bold.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
    ]:
        if all((Path(directory) / name).is_file() for name in (regular, bold)):
            for alias, name in [("PR", regular), ("PRBold", bold)]:
                pdfmetrics.registerFont(TTFont(alias, str(Path(directory) / name)))
            return
    raise InputError("font")


def paragraph(value: Cell, size: int = 10, bold: bool = False,
              color: colors.Color = NAVY) -> Paragraph:
    text = value.text if isinstance(value, Number) else str(value)
    if isinstance(value, Number) and value.value < 0:
        color = colors.HexColor("#A62D40")
    style = ParagraphStyle("cell", fontName="PRBold" if bold else "PR", fontSize=size,
                           leading=size + 3, textColor=color,
                           alignment=0 if isinstance(value, str) else 2)
    return Paragraph(escape(text), style)


def decorate(canvas: Canvas, doc: SimpleDocTemplate) -> None:
    canvas.setFillColor(NAVY)
    canvas.setFont("PRBold", 12)
    canvas.drawString(42, PAGE[1] - 32, "NEXVORA   /   ProfitRadar")
    canvas.setFillColor(TEAL)
    canvas.rect(42, PAGE[1] - 44, WIDTH, 2, fill=1, stroke=0)
    canvas.setFont("PR", 9)
    canvas.drawRightString(PAGE[0] - 42, 20, f"ProfitRadar   /   {doc.page}")


def write_pdf(path: Path, sections: list[Section]) -> None:
    register_fonts()
    doc = SimpleDocTemplate(str(path), pagesize=PAGE, title="Nexvora ProfitRadar",
                            leftMargin=36, rightMargin=36, topMargin=53, bottomMargin=35)
    story = []
    for section in sections:
        if story:
            story.append(PageBreak())
        story.append(paragraph(f"{section.title}   /   {section.currency}", 19, True))
        if section.note:
            story.extend([Spacer(1, 6), paragraph(section.note, 11, True, TEAL)])
        story.append(Spacer(1, 14))
        pairs = [[paragraph(label), paragraph(value, 11, True, TEAL)]
                 for label, value in section.summary]
        if len(pairs) % 2:
            pairs.append(["", ""])
        summary = Table([a + b for a, b in zip(pairs[::2], pairs[1::2])],
                        colWidths=[WIDTH / 2 - 140, 140] * 2)
        summary.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), PALE),
            ("INNERGRID", (0, 0), (-1, -1), 1, colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.extend([summary, Spacer(1, 18)])
        dense = len(section.headers) > 6
        size = 9 if dense else 10
        headers = [paragraph(h, size, True, colors.white) for h in section.headers]
        rows = [[paragraph(v, size) for v in row] for row in section.rows]
        weights = [85, 85, 51, 61, 65, 74, 60, 70, 64, 56, 77] if dense else [1] * len(headers)
        table = LongTable([[paragraph(section.currency, 10, True, colors.white)] + [""] * (len(headers)-1),
                           headers, *rows], colWidths=[WIDTH * w / sum(weights) for w in weights],
                          repeatRows=2, splitInRow=1)
        table.setStyle(TableStyle([
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("BACKGROUND", (0, 1), (-1, 1), TEAL),
            ("ROWBACKGROUNDS", (0, 2), (-1, -1), [PALE, colors.white]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(table)
    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
