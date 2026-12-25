import unittest
from datetime import date
from fractions import Fraction

from profitradar.engine import Order
from profitradar.products import Item, allocate, split_order, summarize_products


class ProductTests(unittest.TestCase):
    def test_minor_units(self) -> None:
        self.assertEqual(allocate(5, {"C": 1, "A": 1, "B": 1}), {"A": 2, "B": 2, "C": 1})
        for total in range(50):
            for weights in [{"A": 0, "B": 5}, {"B": 7, "C": 3, "A": 9}]:
                self.assertEqual(sum(allocate(total, weights).values()), total)

    def test_refund_and_recovery(self) -> None:
        order = Order("1", date.today(), "EUR", 1000, 100, 300, 200, 20, 40, 10, 10)
        lines = [Item("A", 1, 300, 100), Item("B", 1, 100, 300)]
        a, b = split_order(order, lines)
        self.assertEqual((a.net_sales, a.expenses, a.contribution), (600, 110, 490))
        self.assertEqual((b.net_sales, b.expenses, b.contribution), (200, 170, 30))
        self.assertEqual(a.percentage, Fraction(245, 3))

    def test_zero_prices_and_sales(self) -> None:
        order = Order("1", date.today(), "JPY", 10, 0, 10, 0, 9, 0, 0, 0)
        a, b = split_order(order, [Item("A", 2, 0, 0), Item("B", 1, 0, 0)])
        self.assertEqual((a.contribution, b.contribution), (-6, -3))
        self.assertIsNone(a.percentage)

    def test_merge_before_allocation(self) -> None:
        orders = [Order(str(i), date.today(), "EUR", 1, 0, 0, 0, 0, 0, 0, 0) for i in range(2)]
        lines = [Item("B", 1, 1, 0), Item("A", 1, 1, 0), Item("B", 1, 1, 0)]
        b, a = summarize_products(orders, {"0": lines, "1": lines})["EUR"]
        self.assertEqual((b.sku, b.quantity, b.net_sales, a.net_sales), ("B", 4, 2, 0))
