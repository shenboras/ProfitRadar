"""End-to-end behaviour of the public command."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from supplierguard.cli import main
from supplierguard.errors import ErrorCode
from supplierguard.messages import MESSAGES

ROOT = Path(__file__).resolve().parents[1]
COMMON = "store_id,supplier_id,supplier_sku,unit,pack_size,currency"


class Cli(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "report.csv"
        self.files = {
            "store": f"{COMMON},variant_id,regular_price,sale_price\n"
                     "TR-7,acme,009,EA,12,TRY,z1,349.90,299.90\nTR-7,beta,009,EA,1,TRY,B2,41.25,\n",
            "previous": f"{COMMON},cost\nTR-7,beta,009,EA,1,TRY,20\nTR-7,acme,009,EA,12,TRY,310.10\n",
            "current": f"{COMMON},cost\nTR-7,acme,009,EA,12,TRY,305.55\nTR-7,beta,009,EA,1,TRY,20.99\n",
        }

    def arguments(self) -> list[str]:
        arguments = []
        for name, content in self.files.items():
            path = self.folder / f"{name}.csv"
            path.write_bytes(content.encode())
            arguments += [f"--{name}", str(path)]
        return arguments + ["--output", str(self.output)]

    def run_main(self, arguments: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(arguments)
        return code, out.getvalue(), err.getvalue()

    def test_success_with_values_absent_from_samples(self) -> None:
        code, out, err = self.run_main(self.arguments())
        self.assertEqual((code, err), (0, ""))
        self.assertIn("ürün brüt marjı", out)
        self.assertEqual(self.output.read_text(encoding="utf-8").splitlines()[1:], [
            "B2,beta,009,TRY,41.25,20.00,20.99,4.95,49.12,OK",
            "z1,acme,009,TRY,299.90,310.10,305.55,-1.47,-1.88,LOW_MARGIN"])
        for name, content in self.files.items():
            self.assertEqual((self.folder / f"{name}.csv").read_bytes(), content.encode())

    def test_error_has_location_but_no_customer_data(self) -> None:
        self.files["current"] = self.files["current"].replace("305.55", "SECRET99")
        self.output.write_bytes(b"keep")
        code, out, err = self.run_main(self.arguments())
        self.assertEqual((code, out), (2, ""))
        for part in ("INVALID_AMOUNT", "current.csv", "satır 2", "alan cost"):
            self.assertIn(part, err)
        for secret in ("SECRET99", "acme", "Traceback"):
            self.assertNotIn(secret, err)
        self.assertEqual(self.output.read_bytes(), b"keep")

    def test_missing_input_file_returns_one(self) -> None:
        arguments = self.arguments()
        (self.folder / "previous.csv").unlink()
        self.output.write_bytes(b"keep")
        code, _, err = self.run_main(arguments)
        self.assertEqual(code, 1)
        self.assertIn("INPUT_ACCESS", err)
        self.assertEqual(self.output.read_bytes(), b"keep")

    def test_unwritable_output_returns_one(self) -> None:
        self.output = self.folder / "missing" / "report.csv"
        code, _, err = self.run_main(self.arguments())
        self.assertEqual(code, 1)
        self.assertIn("OUTPUT_ACCESS", err)

    def test_output_equal_to_each_input(self) -> None:
        for name in self.files:
            with self.subTest(name=name):
                self.output = self.folder / f"{name}.csv"
                code, _, err = self.run_main(self.arguments())
                self.assertEqual(code, 2)
                self.assertIn("OUTPUT_IS_INPUT", err)
                self.assertEqual(self.output.read_bytes(), self.files[name].encode())

    def test_invalid_arguments(self) -> None:
        valid = self.arguments()
        for arguments in ([], valid[:-2], valid[:-1], valid + ["--secret"], ["--sto"] + valid[1:]):
            with self.subTest(arguments=arguments):
                code, _, err = self.run_main(arguments)
                self.assertEqual(code, 2)
                self.assertIn("INVALID_ARGUMENTS", err)
                self.assertNotIn("--secret", err)
        self.assertFalse(self.output.exists())

    def test_unexpected_failure_has_no_traceback(self) -> None:
        with mock.patch("supplierguard.cli.read_store", side_effect=RuntimeError("SECRET")):
            code, _, err = self.run_main(self.arguments())
        self.assertEqual(code, 1)
        self.assertIn("INTERNAL_ERROR", err)
        self.assertNotIn("SECRET", err)

    def test_every_error_code_has_a_message(self) -> None:
        self.assertEqual(set(MESSAGES), set(ErrorCode))

    def test_module_entry_point_with_legacy_console_encoding(self) -> None:
        for extra, expected in ((self.arguments(), 0), (["--help"], 0), ([], 2)):
            with self.subTest(expected=expected):
                result = subprocess.run(
                    [sys.executable, "-X", "utf8=0", "-m", "supplierguard", *extra], cwd=ROOT,
                    capture_output=True, timeout=20, env={**os.environ,
                                                          "PYTHONIOENCODING": "cp1252"})
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
