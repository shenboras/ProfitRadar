"""Report rendering and atomic replacement."""
import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from supplierguard.calculation import ReportRow
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.report import ensure_output_is_not_input, render_report, write_atomic


class Render(unittest.TestCase):
    def test_sorting_and_format(self) -> None:
        rows = [ReportRow(name, "S", "001", "TRY", Decimal("5"), Decimal("4.5"), Decimal("6"),
                          Decimal("33.33"), Decimal("-20.00"), "COST_UP|LOW_MARGIN")
                for name in ("v10", "v2", "V3")]
        lines = render_report(rows).split("\r\n")
        self.assertEqual(lines[0], "variant_id,supplier_id,supplier_sku,currency,effective_price,"
                                   "previous_cost,current_cost,cost_change_pct,margin_pct,status")
        self.assertEqual(lines[1], "V3,S,001,TRY,5.00,4.50,6.00,33.33,-20.00,COST_UP|LOW_MARGIN")
        self.assertEqual([line.split(",")[0] for line in lines[1:]], ["V3", "v10", "v2", ""])


class AtomicWrite(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "report.csv"

    def assert_write_fails(self, path: Path) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            write_atomic(path, "new")
        self.assertEqual(caught.exception.code, ErrorCode.OUTPUT_ACCESS)

    def test_creates_and_replaces(self) -> None:
        for content in ("ilk\n", "ikinci ş\n"):
            write_atomic(self.output, content)
            self.assertEqual(self.output.read_bytes(), content.encode("utf-8"))
        self.assertEqual(list(self.folder.iterdir()), [self.output])

    def test_failures_keep_old_report_and_remove_temporary_file(self) -> None:
        self.output.write_bytes(b"keep")
        for target in ("os.replace", "os.fsync"):
            with self.subTest(target=target), \
                    mock.patch(f"supplierguard.report.{target}", side_effect=PermissionError):
                self.assert_write_fails(self.output)
            self.assertEqual(self.output.read_bytes(), b"keep")
            self.assertEqual(list(self.folder.iterdir()), [self.output])

    def test_interrupt_removes_temporary_file(self) -> None:
        with mock.patch("supplierguard.report.os.fsync", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                write_atomic(self.output, "new")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_missing_folder_and_directory_target(self) -> None:
        self.assert_write_fails(self.folder / "missing" / "report.csv")
        self.output.mkdir()
        self.assert_write_fails(self.output)
        self.assertEqual(list(self.folder.iterdir()), [self.output])

    @unittest.skipIf(os.name == "nt", "POSIX permissions")
    def test_existing_permissions_are_kept(self) -> None:
        self.output.write_bytes(b"old")
        self.output.chmod(0o600)
        write_atomic(self.output, "new")
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)


class OutputPath(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "store.csv"
        self.source.write_bytes(b"data")

    def assert_rejected(self, output: Path) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            ensure_output_is_not_input(output, [self.source])
        self.assertEqual(caught.exception.code, ErrorCode.OUTPUT_IS_INPUT)

    def test_same_and_equivalent_paths(self) -> None:
        (self.folder / "sub").mkdir()
        self.assert_rejected(self.source)
        self.assert_rejected(self.folder / "sub" / ".." / "store.csv")

    def test_links(self) -> None:
        soft, hard = self.folder / "soft.csv", self.folder / "hard.csv"
        try:
            soft.symlink_to(self.source)
            os.link(self.source, hard)
        except OSError as error:
            self.skipTest(f"links unavailable: {type(error).__name__}")
        self.assert_rejected(soft)
        self.assert_rejected(hard)

    def test_different_path_is_allowed(self) -> None:
        ensure_output_is_not_input(self.folder / "report.csv", [self.source])


if __name__ == "__main__":
    unittest.main()
