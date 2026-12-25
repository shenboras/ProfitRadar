import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from profitradar.export import save_reports
from profitradar.i18n import InputError
from profitradar.licensing import Status
from profitradar.reconcile import check_file
from profitradar.reports import EXAMPLES, calculate, examples


class StandardTests(unittest.TestCase):
    def test_reports(self) -> None:
        with patch("profitradar.license_store.current", return_value=Status("license_free")):
            for mode in ("standard", "cost", "full"):
                self.assertTrue(calculate(mode, examples(mode)))
            for mode in ("products", "shopify_ads", "ads"):
                with self.assertRaises(InputError):
                    calculate(mode, {})
            result = calculate("standard", examples("standard"))
            with self.assertRaises(InputError):
                check_file(result, "standard", Path("missing.csv"))
            with TemporaryDirectory() as folder:
                for kind in ("xlsx", "pdf"):
                    with self.assertRaises(InputError):
                        save_reports(result, "standard", "tr", {kind: Path(folder) / ("x." + kind)})
                self.assertFalse(list(Path(folder).iterdir()))

    def test_cli_denial(self) -> None:
        with TemporaryDirectory() as folder:
            for flags in [
                ["profitradar", "examples/orders.csv", "--ads"],
                ["profitradar", "examples/orders.csv", "--xlsx", str(Path(folder) / "r.xlsx")],
                ["profitradar.pilot", "--standard", "examples/orders.csv",
                 "--controls", "examples/control_standard.csv"],
            ]:
                run = subprocess.run([sys.executable, "-m", *flags], cwd=EXAMPLES.parent,
                                     env=dict(os.environ, HOME=folder), capture_output=True, text=True)
                self.assertEqual(run.returncode, 1)
                self.assertIn("Pro", run.stderr)
                self.assertEqual(run.stdout, "")
            self.assertFalse((Path(folder) / "r.xlsx").exists())
