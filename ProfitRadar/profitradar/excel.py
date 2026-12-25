"""Write a filterable, formula-free snapshot of each currency."""

from functools import lru_cache
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .document import Cell, Number, Section

NAVY = "152940"
TEAL = "08776B"


@lru_cache(maxsize=32)
def cell_style(bg: str, color: str, bold: bool, size: int, wrap: bool) -> tuple[PatternFill, Font, Alignment]:
    """Reuse the fixed palette. Never cache cell contents or workbook objects."""
    return (
        PatternFill("solid", fgColor=bg),
        Font(name="Calibri", size=size, bold=bold, color=color),
        Alignment(vertical="center", wrap_text=wrap, indent=1),
    )


def put(sheet: Worksheet, row: int, col: int, value: Cell, bg: str,
        color: str = NAVY, bold: bool = False, size: int = 11) -> None:
    cell = sheet.cell(row, col)
    if isinstance(value, Number):
        cell.value = value.value
        cell.number_format = value.pattern
        if value.value < 0:
            color = "AA253B"
    elif isinstance(value, str):
        if len(value) > 32767:
            raise ValueError("Excel cell length exceeded")
        cell.value = value
        cell.data_type = "s"
    else:
        cell.value = value
    cell.fill, cell.font, cell.alignment = cell_style(bg, color, bold, size, isinstance(value, str))


def write_excel(path: Path, sections: list[Section]) -> None:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for section in sections:
        sheet = workbook.create_sheet(section.currency)
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        last = len(section.headers)
        for index, header in enumerate(section.headers, 1):
            width = max(21, len(header) + 6, 39 if index == 1 else 0)
            for values in section.rows:
                value = values[index - 1]
                width = max(width, len(value.text if isinstance(value, Number) else str(value)) + 6)
            sheet.column_dimensions[get_column_letter(index)].width = min(64, width)
        title = f"NEXVORA   /   ProfitRadar     •     {section.title}     /     {section.currency}"
        for row, text in [(1, title), (2, section.note)]:
            sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=last)
            put(sheet, row, 1, text, NAVY if row == 1 else "E6F4F2",
                "FFFFFF" if row == 1 else TEAL, True, 15 if row == 1 else 11)
            sheet.row_dimensions[row].height = 40 if row == 1 else (48 if len(text) > 65 else 25)
        for row, (label, value) in enumerate(section.summary, 3):
            put(sheet, row, 1, label, "F0F5F9")
            put(sheet, row, 2, value, "E6F4F2", TEAL, True)
            sheet.row_dimensions[row].height = 23
        start = len(section.summary) + 4
        for col, header in enumerate(section.headers, 1):
            put(sheet, start, col, header, TEAL, "FFFFFF", True)
        sheet.row_dimensions[start].height = 34
        for row, values in enumerate(section.rows, start + 1):
            for col, value in enumerate(values, 1):
                put(sheet, row, col, value, "F0F5F9" if row % 2 else "FFFFFF")
            sheet.row_dimensions[row].height = 23 if not any(
                isinstance(v, str) and len(v) > 48 for v in values) else None
        sheet.auto_filter.ref = f"A{start}:{get_column_letter(last)}{sheet.max_row}"
        sheet.freeze_panes = f"B{start + 1}"
        sheet.print_title_rows = f"{start}:{start}"
    workbook.save(path)
