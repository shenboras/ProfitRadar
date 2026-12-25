from .paid import run_paid
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.reports import EXAMPLES


class PilotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.folder / "check.json"

    def run_pilot(self, *args: str) -> subprocess.CompletedProcess[str]:
        return run_paid([sys.executable, "-m", "profitradar.pilot", *args,
                               "--json", str(self.out)], cwd=EXAMPLES.parent, text=True, capture_output=True)

    def test_demo(self) -> None:
        self.assertEqual(self.run_pilot("--demo").returncode, 0)
        original = self.out.read_text()
        data = json.loads(original)
        self.assertEqual(data["source"], "demo")
        self.assertTrue(data["totals_match"])
        self.assertEqual(len(data["checks"]), 6)
        self.assertEqual(self.run_pilot("--demo").returncode, 1)
        self.assertEqual(self.out.read_text(), original)

    def test_local_difference(self) -> None:
        path = self.folder / "private.csv"
        path.write_text((EXAMPLES / "control_standard.csv").read_text().replace(",79,", ",78.99,"))
        result = self.run_pilot("--standard", "examples/orders.csv", "--controls", str(path),
                                "--campaigns", "examples/campaigns.csv")
        self.assertEqual(result.returncode, 3)
        self.assertIn("fark 0,01", result.stdout)
        data = self.out.read_text()
        self.assertFalse(json.loads(data)["totals_match"])
        for value in ["private", "A-1001", "Winter", "Search", "78.99", "orders.csv"]:
            self.assertNotIn(value, data)

    def test_bad_input(self) -> None:
        self.assertEqual(self.run_pilot("--shopify", "examples/products.csv").returncode, 2)
        self.assertEqual(self.run_pilot("--standard", "examples/orders.csv",
                                       "--controls", "examples/orders.csv").returncode, 1)
        self.assertFalse(self.out.exists())

    def test_shopify_without_campaigns(self) -> None:
        result = self.run_pilot("--shopify", "examples/products.csv", "--controls",
                                "examples/control_shopify.csv", "--sku-costs", "examples/sku_costs.csv",
                                "--expenses", "examples/expenses.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(self.out.read_text())["campaign_mapping"])
