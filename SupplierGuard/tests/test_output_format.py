"""v0.2 optional report format for Turkish Excel."""
import contextlib
import csv
import io
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from supplierguard.calculation import ReportRow
from supplierguard.cli import main
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.options import parse_output_format
from supplierguard.report import EXCEL_TR, STANDARD, render_report

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "shopify"
BOM = b"\xef\xbb\xbf"


class Parsing(unittest.TestCase):
    def test_values(self) -> None:
        for value, expected in ((None, STANDARD), ("standard", STANDARD), ("excel-tr", EXCEL_TR)):
            self.assertIs(parse_output_format(value), expected)
        for value in ("", "excel", "EXCEL-TR", "excel-tr ", "csv"):
            with self.subTest(value=value), self.assertRaises(SupplierGuardError) as caught:
                parse_output_format(value)
            self.assertEqual((caught.exception.code, caught.exception.field),
                             (ErrorCode.INVALID_OUTPUT_FORMAT, "--output-format"))


class Rendering(unittest.TestCase):
    def test_only_numbers_change_their_separator(self) -> None:
        row = ReportRow("V.1", "S.2", "0.50", "TRY", Decimal("1250"), Decimal("4.5"),
                        Decimal("6"), Decimal("33.33"), Decimal("-20.00"), "COST_UP|LOW_MARGIN")
        self.assertEqual(
            render_report([row], EXCEL_TR),
            "\ufeffvariant_id;supplier_id;supplier_sku;currency;effective_price;previous_cost;"
            "current_cost;cost_change_pct;margin_pct;status\r\n"
            "V.1;S.2;0.50;TRY;1250,00;4,50;6,00;33,33;-20,00;COST_UP|LOW_MARGIN\r\n")
        self.assertEqual(render_report([row]), render_report([row], STANDARD))
        self.assertNotIn("\ufeff", render_report([row]))


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_example(self, name: str, *extra: str) -> tuple[int, str, Path, Path]:
        report, unlisted = self.folder / f"{name}.csv", self.folder / f"{name}-unlisted.csv"
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = main(["--store", str(EXAMPLES / "store_export_multi_supplier.csv"),
                         "--previous", str(EXAMPLES / "supplier_previous.csv"),
                         "--current", str(EXAMPLES / "supplier_current.csv"),
                         "--mapping", str(EXAMPLES / "mapping.csv"),
                         "--previous-date", "2026-11-01", "--current-date", "2026-12-01",
                         "--output", str(report), "--unlisted-output", str(unlisted), *extra])
        return code, err.getvalue(), report, unlisted

    def read(self, path: Path, delimiter: str) -> list[list[str]]:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.reader(stream, delimiter=delimiter, strict=True))

    def test_both_files_hold_the_same_data(self) -> None:
        code, err, *standard = self.run_example("standard")
        self.assertEqual((code, err), (0, ""))
        code, err, *excel = self.run_example("excel", "--output-format", "excel-tr")
        self.assertEqual((code, err), (0, ""))
        for plain, turkish in zip(standard, excel):
            self.assertFalse(plain.read_bytes().startswith(BOM))
            self.assertTrue(turkish.read_bytes().startswith(BOM + plain.read_bytes()[:5]))
        self.assertEqual(self.read(standard[1], ","), self.read(excel[1], ";"))
        numeric = slice(4, 9)
        expected = self.read(standard[0], ",")
        for row in expected[1:]:
            row[numeric] = [value.replace(".", ",") for value in row[numeric]]
        self.assertEqual(self.read(excel[0], ";"), expected)

    def test_invalid_format_keeps_the_report(self) -> None:
        (self.folder / "r.csv").write_bytes(b"keep")
        code, err, report, unlisted = self.run_example("r", "--output-format", "SECRET")
        self.assertEqual(code, 2)
        self.assertIn("INVALID_OUTPUT_FORMAT", err)
        self.assertNotIn("SECRET", err)
        self.assertEqual(report.read_bytes(), b"keep")
        self.assertFalse(unlisted.exists())


if __name__ == "__main__":
    unittest.main()
