import unittest
from .paid import active_license
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.document import sections
from profitradar.reports import FIELDS, calculate, examples


@unittest.skipUnless(find_spec("openpyxl"), "openpyxl")
class ExcelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_reopen(self) -> None:
        from openpyxl import load_workbook
        from profitradar.excel import write_excel

        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.xlsx"
            for mode in FIELDS:
                data = sections(calculate(mode, examples(mode)), mode, "bg")
                write_excel(path, data)
                book = load_workbook(path)
                self.assertEqual(book.sheetnames, [s.currency for s in data])
                for sheet, section in zip(book, data):
                    self.assertTrue(sheet.auto_filter.ref)
                    self.assertEqual(sheet.max_row, 4 + len(section.summary) + len(section.rows))
                if mode == "standard":
                    self.assertEqual(book.active["B6"].value, 67)
                    self.assertEqual(book.active["B7"].value, 0.1576)
                    self.assertEqual(book.active["B7"].number_format, "0.00%")
                book.close()

    def test_literal_text(self) -> None:
        from openpyxl import load_workbook
        from profitradar.excel import write_excel

        data = sections(calculate("standard", examples("standard")), "standard", "en")
        data[0].rows[0] = ("=1+2", *data[0].rows[0][1:])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.xlsx"
            write_excel(path, data)
            book = load_workbook(path)
            self.assertEqual(book.active["A13"].data_type, "s")
            self.assertEqual(book.active["A13"].value, "=1+2")
            book.close()
