import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.costs import load_catalog, load_expenses
from profitradar.shopify import build_orders, load_purchases
from .test_costs import EXAMPLES


class ShopifyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = load_catalog(EXAMPLES / "sku_costs.csv")
        self.source = EXAMPLES / "shopify.csv"
        self.purchases = load_purchases(self.source, self.catalog)
        self.expenses = load_expenses(EXAMPLES / "expenses.csv")

    def test_grouping(self) -> None:
        first, second, third = self.purchases
        self.assertEqual(first.created, date(2026, 12, 1))
        self.assertEqual([first.product_cost, second.product_cost, third.product_cost],
                         [4500, 1250, 1400])
        orders = build_orders(self.purchases, self.expenses)
        self.assertEqual([o.net_sales for o in orders], [10500, 0, 3000])
        self.assertEqual([o.contribution for o in orders], [3400, -700, 1000])

    def test_invalid_lines(self) -> None:
        data = self.source.read_text()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            for old, new in [
                ("BAG", "bag"), ("BAG", ""), ("BAG,1", "BAG,0"), ("BAG,1", "BAG,1.5"),
                ("#101,,,,,,", "#101,,USD,,,,"), ("#101,,,,,,", "#101,,,100,,,"),
                ("#103", "#101"), ("2026-12-01", "2026-02-30"), ("Subtotal", "Missing"),
                ("Taxes", "Shipping"), ("EUR,100", "EUR,-100"),
            ]:
                path.write_text(data.replace(old, new))
                with self.subTest(new=new), self.assertRaisesRegex(ValueError, "satır"):
                    load_purchases(path, self.catalog)

    def test_invalid_adjustments(self) -> None:
        original = self.expenses["#102"]
        for change in [dict(refund=0), dict(refund=2100), dict(recovered_cost=1251),
                       dict(currency="USD")]:
            self.expenses["#102"] = replace(original, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                build_orders(self.purchases, self.expenses)

    def test_exact_match(self) -> None:
        with self.assertRaises(ValueError):
            build_orders(self.purchases[:1], self.expenses)
        del self.expenses["#102"]
        with self.assertRaises(ValueError):
            build_orders(self.purchases, self.expenses)
