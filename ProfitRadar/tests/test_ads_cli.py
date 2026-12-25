from .paid import run_paid
import subprocess
import sys
import unittest

from profitradar.reports import EXAMPLES


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return run_paid([sys.executable, "-m", "profitradar", *args], cwd=EXAMPLES.parent,
                          capture_output=True, text=True)


class AdCliTests(unittest.TestCase):
    def test_without_mapping(self) -> None:
        result = run_cli("examples/orders.csv", "--ads")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Reklam gideri: 79,00 EUR", result.stdout)
        self.assertIn("Katkı: 67,00 EUR", result.stdout)
        self.assertNotIn("ROAS:", result.stdout)

    def test_shopify(self) -> None:
        result = run_cli("examples/shopify.csv", "--ads", "--sku-costs", "examples/sku_costs.csv",
                         "--expenses", "examples/expenses.csv", "--campaigns", "examples/shopify_campaigns.csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ROAS: 7,00×", result.stdout)
        self.assertIn("ROAS: 0,00×", result.stdout)
        self.assertIn("Katkı: 10,00 USD", result.stdout)

    def test_errors_are_atomic(self) -> None:
        for flags, code in [
            (["--ads", "--campaigns", "examples/shopify_campaigns.csv"], 1),
            (["--ads", "--products"], 2),
            (["--campaigns", "examples/campaigns.csv"], 2),
            (["--ads", "--sku-costs", "examples/sku_costs.csv"], 2),
        ]:
            with self.subTest(flags=flags):
                result = run_cli("examples/orders.csv", *flags)
                self.assertEqual(result.returncode, code)
                self.assertEqual(result.stdout, "")
