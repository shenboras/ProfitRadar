from .paid import run_paid
import unittest
from .paid import active_license
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.i18n import InputError
from profitradar.reports import calculate, examples


class ProductReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_totals(self) -> None:
        result = calculate("products", examples("products"))
        self.assertEqual(set(result.products), {"EUR", "USD"})
        self.assertEqual([(p.sku, p.quantity, p.net_sales, p.expenses, p.contribution)
                          for p in result.products["EUR"]],
                         [("MUG", 3, 6300, 4760, 1540), ("BAG", 1, 4200, 3040, 1160)])
        self.assertEqual(result.products["USD"][0].contribution, 1000)
        for report in result.reports:
            rows = result.products[report.currency]
            for field in ("net_sales", "expenses", "contribution"):
                self.assertEqual(sum(getattr(r, field) for r in rows), getattr(report, field))

    def test_optional_price(self) -> None:
        files = examples("full")
        self.assertEqual(calculate("full", files).reports[0].contribution, 2700)
        with self.assertRaisesRegex(InputError, "Lineitem price"):
            calculate("products", files)

    def test_invalid_price(self) -> None:
        files = examples("products")
        data = files["orders"].read_text()
        with TemporaryDirectory() as directory:
            files["orders"] = Path(directory) / "prices.csv"
            for price in ["", "-1", "0.001", "bad"]:
                files["orders"].write_text(data.replace(",30\n", "," + price + "\n"))
                with self.subTest(price=price), self.assertRaisesRegex(InputError, "satır 5.*Lineitem price"):
                    calculate("products", files)


class ProductCliTests(unittest.TestCase):
    def test_cli(self) -> None:
        import subprocess
        import sys

        files = examples("products")
        command = [sys.executable, "-m", "profitradar", str(files["orders"]), "--products"]
        options = ["--sku-costs", str(files["sku"]), "--expenses", str(files["expenses"])]
        for extra, expected in [([], 2), (options, 0)]:
            result = run_paid(command + extra, capture_output=True, text=True,
                                    cwd=files["orders"].parents[1])
            self.assertEqual(result.returncode, expected, result.stderr)
            if expected:
                self.assertEqual(result.stdout, "")
            else:
                self.assertIn("MUG | 3 | 63,00 | 47,60 | 15,40 | %24,44", result.stdout)
