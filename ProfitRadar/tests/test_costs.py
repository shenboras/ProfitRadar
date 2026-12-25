import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.costs import load_catalog, load_expenses

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class CostTests(unittest.TestCase):
    def test_currency_key(self) -> None:
        catalog = load_catalog(EXAMPLES / "sku_costs.csv")
        self.assertEqual(catalog["MUG", "EUR"], 1250)
        self.assertEqual(catalog["MUG", "USD"], 1400)

    def test_invalid_costs(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cost.csv"
            for row in ["A,EUR,", "A,EUR,-1", "A,JPY,0.1", ",EUR,1", "A,EUR,1\nA,EUR,2"]:
                path.write_text("sku,currency,unit_cost\n" + row)
                with self.subTest(row=row), self.assertRaises(ValueError):
                    load_catalog(path)

    def test_expenses(self) -> None:
        data = (EXAMPLES / "expenses.csv").read_text()
        self.assertEqual(load_expenses(EXAMPLES / "expenses.csv")["#102"].recovered_cost, 1250)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "expenses.csv"
            for invalid in [data.replace(",8,", ",,"), data.replace("#102", "#101")]:
                path.write_text(invalid)
                with self.assertRaises(ValueError):
                    load_expenses(path)
