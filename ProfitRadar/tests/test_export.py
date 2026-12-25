from .paid import run_paid
import subprocess
import sys
import unittest
from .paid import active_license
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from profitradar.export import save_reports
from profitradar.i18n import InputError
from profitradar.reports import EXAMPLES, calculate, examples


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.result = calculate("standard", examples("standard"))

    def test_protect_files(self) -> None:
        for filename in ["old.xlsx", "orders.csv"]:
            path = self.folder / filename
            path.write_bytes(b"original")
            with self.assertRaises(InputError):
                save_reports(self.result, "standard", "tr", {"xlsx": path})
            self.assertEqual(path.read_bytes(), b"original")

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("reportlab"), "export packages")
    def test_staging(self) -> None:
        paths = {kind: self.folder / ("test." + kind) for kind in ("xlsx", "pdf")}
        with patch("profitradar.pdf.write_pdf", side_effect=OSError("failure")):
            with self.assertRaises(OSError):
                save_reports(self.result, "standard", "tr", paths)
        self.assertEqual(list(self.folder.iterdir()), [])

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("reportlab"), "export packages")
    def test_cli(self) -> None:
        from openpyxl import load_workbook

        command = [sys.executable, "-m", "profitradar", "examples/orders.csv", "--export-lang", "en",
                   "--xlsx", str(self.folder / "out.xlsx"), "--pdf", str(self.folder / "out.pdf")]
        for extra, expected in [([], 0), ([], 1), (["--overwrite"], 0)]:
            result = run_paid(command + extra, cwd=EXAMPLES.parent, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected, result.stderr)
        self.assertTrue((self.folder / "out.pdf").read_bytes().startswith(b"%PDF"))
        book = load_workbook(self.folder / "out.xlsx")
        self.assertEqual(book.active["A6"].value, "Contribution")
        book.close()
