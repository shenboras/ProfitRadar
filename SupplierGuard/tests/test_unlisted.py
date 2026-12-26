"""v0.2 exception: store variants that belong to other suppliers."""
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from supplierguard.cli import main
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.report import write_files

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "shopify"
DATES = ("--previous-date", "2026-11-01", "--current-date", "2026-12-01")
STORE_HEADER = "Variant SKU,Variant Price,Variant Compare At Price\n"
COST_HEADER = "Stok Kodu,Birim Fiyat\n"
LIST_HEADER = "store_line,variant_id,supplier_sku"


class Unlisted(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.report = self.folder / "report.csv"
        self.unlisted = self.folder / "unlisted.csv"
        self.files = {"store": STORE_HEADER + "B,10,\nz9,20,\nA,10,\nOther-1,30,40\n",
                      "previous": COST_HEADER + "A,5\nB,5\n",
                      "current": COST_HEADER + "B,6\nA,5\n"}

    def run_main(self, *extra: str, mapped: bool = True,
                 store: Path | None = None) -> tuple[int, str, str]:
        arguments = ["--output", str(self.report)]
        for name, content in self.files.items():
            path = self.folder / f"{name}.csv"
            path.write_bytes(content.encode())
            arguments += [f"--{name}", str(store if store and name == "store" else path)]
        if mapped:
            arguments += ["--mapping", str(EXAMPLES / "mapping.csv"), *DATES]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*arguments, *extra])
        return code, out.getvalue(), err.getvalue()

    def allowed(self, **options) -> tuple[int, str, str]:
        return self.run_main("--unlisted-output", str(self.unlisted), **options)

    def lines(self, path: Path) -> list[str]:
        return path.read_text(encoding="utf-8").splitlines()

    def test_without_permission_the_run_stops(self) -> None:
        code, _, err = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("MISSING_KEY", err)
        self.assertFalse(self.report.exists())

    def test_unlisted_variants_are_reported_separately(self) -> None:
        code, out, err = self.allowed()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([line.split(",")[0] for line in self.lines(self.report)[1:]], ["A", "B"])
        self.assertEqual(self.lines(self.unlisted),
                         [LIST_HEADER, "5,Other-1,Other-1", "3,z9,z9"])
        self.assertIn("2 varyant, 1 varyantta", out)
        self.assertIn("alınmayan varyant sayısı: 2", out)
        self.assertIn(str(self.unlisted), out)

    def test_report_equals_a_run_without_other_suppliers(self) -> None:
        self.assertEqual(self.allowed()[0], 0)
        with_exception = self.report.read_bytes()
        self.files["store"] = STORE_HEADER + "B,10,\nA,10,\n"
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.report.read_bytes(), with_exception)

    def test_empty_list_replaces_a_stale_one(self) -> None:
        self.unlisted.write_bytes(b"stale")
        self.files["store"] = STORE_HEADER + "B,10,\nA,10,\n"
        code, out, _ = self.allowed()
        self.assertEqual((code, self.lines(self.unlisted)), (0, [LIST_HEADER]))
        self.assertIn("alınmayan varyant sayısı: 0", out)

    def assert_stops(self, code_text: str, expected: int = 2) -> str:
        self.report.write_bytes(b"keep")
        self.unlisted.write_bytes(b"keep too")
        code, _, err = self.allowed()
        self.assertEqual(code, expected)
        self.assertIn(code_text, err)
        self.assertEqual(self.report.read_bytes(), b"keep")
        self.assertEqual(self.unlisted.read_bytes(), b"keep too")
        return err

    def test_a_cost_in_only_one_list_still_stops(self) -> None:
        for name, other in (("previous", "current"), ("current", "previous")):
            with self.subTest(name=name):
                original = self.files[name]
                self.files[name] += "z9,7\n"
                self.assertIn(f"{other}.csv", self.assert_stops("MISSING_KEY"))
                self.files[name] = original

    def test_misspelled_store_sku_cannot_slip_into_the_list(self) -> None:
        self.files["store"] = self.files["store"].replace("B,10", "b,10")
        self.assert_stops("UNKNOWN_KEY")

    def test_unlisted_rows_are_still_validated(self) -> None:
        for row, code_text in (("z9,0,", "INVALID_AMOUNT"), (",20,", "INVALID_IDENTIFIER"),
                               ("A,20,", "DUPLICATE_KEY")):
            with self.subTest(row=row):
                original = self.files["store"]
                self.files["store"] = original.replace("z9,20,", row)
                self.assert_stops(code_text)
                self.files["store"] = original

    def test_requires_mapping(self) -> None:
        code, _, err = self.allowed(mapped=False)
        self.assertEqual(code, 2)
        self.assertIn("UNLISTED_NEEDS_MAPPING", err)

    def test_list_path_must_differ_from_inputs_and_report(self) -> None:
        for name in ("store", "previous", "current"):
            self.unlisted = self.folder / f"{name}.csv"
            code, _, err = self.allowed()
            self.assertEqual(code, 2)
            self.assertIn("OUTPUT_IS_INPUT", err)
            self.assertEqual(self.unlisted.read_bytes(), self.files[name].encode())
        for path in (self.report, self.folder / "x" / ".." / "report.csv"):
            self.unlisted = path
            code, _, err = self.allowed()
            self.assertEqual(code, 2)
            self.assertIn("OUTPUTS_ARE_SAME", err)
        self.assertFalse(self.report.exists())

    def test_multi_supplier_example(self) -> None:
        for name in ("previous", "current"):
            self.files[name] = (EXAMPLES / f"supplier_{name}.csv").read_text(encoding="utf-8")
        code, _, err = self.allowed(store=EXAMPLES / "store_export_multi_supplier.csv")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([line.split(",")[1] for line in self.lines(self.unlisted)[1:]],
                         ["CANTA-3", "SAAT-9"])
        combined = self.report.read_bytes()
        self.assertEqual(self.run_main(store=EXAMPLES / "store_export.csv")[0], 0)
        self.assertEqual(self.report.read_bytes(), combined)


class WriteFiles(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.first, self.second = self.folder / "list.csv", self.folder / "report.csv"

    def write_with_second_replace_failing(self) -> None:
        real_replace = os.replace

        def replace(source, target) -> None:
            if Path(target).name == "report.csv":  # for example open in Excel on Windows
                raise PermissionError
            real_replace(source, target)

        with mock.patch("supplierguard.report.os.replace", replace):
            with self.assertRaises(SupplierGuardError) as caught:
                write_files([(self.first, "new list"), (self.second, "new report")])
        self.assertEqual((caught.exception.code, caught.exception.path),
                         (ErrorCode.OUTPUT_ACCESS, self.second))

    def test_both_are_written(self) -> None:
        write_files([(self.first, "a"), (self.second, "b")])
        self.assertEqual((self.first.read_bytes(), self.second.read_bytes()), (b"a", b"b"))
        self.assertEqual(sorted(os.listdir(self.folder)), ["list.csv", "report.csv"])

    def test_failure_restores_both_old_files(self) -> None:
        self.first.write_bytes(b"old list")
        self.second.write_bytes(b"old report")
        self.write_with_second_replace_failing()
        self.assertEqual((self.first.read_bytes(), self.second.read_bytes()),
                         (b"old list", b"old report"))
        self.assertEqual(sorted(os.listdir(self.folder)), ["list.csv", "report.csv"])

    def test_failure_removes_a_new_first_file(self) -> None:
        self.write_with_second_replace_failing()
        self.assertEqual(os.listdir(self.folder), [])


if __name__ == "__main__":
    unittest.main()
