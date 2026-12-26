"""Run the public CLI against fixed fixtures and isolated negative cases."""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"


def read_csv(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream, strict=True))


class Acceptance(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "report.csv"
        self.inputs = {name: read_csv(SAMPLES / f"{name}.csv")
                       for name in ("store", "previous", "current")}

    def invoke(self) -> subprocess.CompletedProcess:
        command = [sys.executable, "-m", "supplierguard"]
        originals = {}
        for name, rows in self.inputs.items():
            path = self.folder / f"{name}.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                csv.writer(stream).writerows(rows)
            originals[path] = path.read_bytes()
            command.extend([f"--{name}", str(path)])
        result = subprocess.run(command + ["--output", str(self.output)],
                                cwd=ROOT, capture_output=True, timeout=20)
        for path, content in originals.items():
            self.assertEqual(path.read_bytes(), content)
        return result

    def test_reference_report(self) -> None:
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_csv(self.output), read_csv(SAMPLES / "expected.csv"))

    def test_invalid_data_preserves_report(self) -> None:
        for name, field, value in [
            ("current", "currency", "USD"), ("previous", "unit", "KG"),
            ("current", "pack_size", "999"), ("previous", "cost", "0"),
            ("current", "cost", "NaN"), ("store", "sale_price", "101.00"),
            ("store", "regular_price", "0"), ("current", "supplier_sku", "UNKNOWN"),
            ("store", "variant_id", "V002"),
        ]:
            with self.subTest(name=name, field=field):
                rows = self.inputs[name]
                rows[1][rows[0].index(field)] = value
                self.output.write_bytes(b"keep")
                result = self.invoke()
                self.inputs[name] = read_csv(SAMPLES / f"{name}.csv")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertTrue(result.stderr.strip())
                self.assertEqual(self.output.read_bytes(), b"keep")

    def test_missing_or_duplicate(self) -> None:
        for name in self.inputs:
            for delta in (-1, 1):
                with self.subTest(name=name, delta=delta):
                    rows = read_csv(SAMPLES / f"{name}.csv")
                    self.inputs[name] = rows[:-1] if delta < 0 else rows + rows[-1:]
                    result = self.invoke()
                    self.inputs[name] = rows
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertTrue(result.stderr.strip())
                    self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
