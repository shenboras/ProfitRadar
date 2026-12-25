import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .test_reader import HEADER, ROW, SAMPLE


def run_cli(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-m", "profitradar", str(path)],
                          capture_output=True, text=True, cwd=SAMPLE.parents[1])


class CliTests(unittest.TestCase):
    def test_example(self) -> None:
        result = run_cli(SAMPLE)
        self.assertEqual(result.returncode, 0, result.stderr)
        for expected in ["%15,76", "67,00 EUR", "(2): -20,00 EUR", "Başabaş: A-1006"]:
            self.assertIn(expected, result.stdout)

    def test_no_partial_report(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "orders.csv"
            for data, message in [(f"{HEADER}\n{ROW}\n{ROW}".encode(), "Satır 3 — mükerrer"),
                                  (b"\xff", "UTF-8")]:
                path.write_bytes(data)
                result = run_cli(path)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn(message, result.stderr)

    def test_multiple_currencies(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "orders.csv"
            path.write_text(f"{HEADER}\n{ROW}\nB,2026-01-01,JPY,5,0,5,0,1,0,0,0",
                            encoding="utf-8-sig")
            result = run_cli(path)
            self.assertEqual(result.returncode, 0, result.stderr)
            for expected in ["34,00 EUR", "-1 JPY", "tanımsız"]:
                self.assertIn(expected, result.stdout)
