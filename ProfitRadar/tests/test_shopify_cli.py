import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from .test_costs import EXAMPLES


def run_shopify(source: Path, *options: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "profitradar", str(source), "--sku-costs",
         "examples/sku_costs.csv", *options],
        cwd=EXAMPLES.parent, capture_output=True, text=True,
    )


class ShopifyCliTests(unittest.TestCase):
    def test_cost_only(self) -> None:
        result = run_shopify(EXAMPLES / "shopify.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("#101: 45,00 EUR", result.stdout)
        self.assertNotIn("Katkı", result.stdout)

    def test_report(self) -> None:
        result = run_shopify(EXAMPLES / "shopify.csv", "--expenses", "examples/expenses.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        for expected in ["EUR | 2 sipariş", "Katkı: 27,00 EUR", "%25,71", "Katkı: 10,00 USD"]:
            self.assertIn(expected, result.stdout)

    def test_unknown_last_sku(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "broken.csv"
            data = (EXAMPLES / "shopify.csv").read_text()
            path.write_text(data.replace("MUG,1,0,0", "UNKNOWN,1,0,0"), encoding="utf-8-sig")
            result = run_shopify(path)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("UNKNOWN", result.stderr)
            self.assertIn("satır 5", result.stderr)
