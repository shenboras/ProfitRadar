import unittest
from datetime import date
from fractions import Fraction

from profitradar.engine import Order, summarize


class EngineTests(unittest.TestCase):
    def test_order(self) -> None:
        order = Order("A", date.today(), "EUR", 10000, 500, 2000, 4500, 800, 300, 1500, 50)
        self.assertEqual((order.net_sales, order.expenses, order.contribution), (8500, 7150, 1350))

    def test_weighted_percentage_and_separate_currencies(self) -> None:
        eur, usd = summarize([
            Order("A", date.today(), "USD", 10, 2, 12, 0, 1, 0, 0, 0),
            Order("B", date.today(), "EUR", 1, 0, 0, 1, 0, 0, 0, 0),
            Order("C", date.today(), "EUR", 2, 0, 0, 1, 0, 0, 0, 0),
        ])
        self.assertEqual(eur.percentage, Fraction(100, 3))
        self.assertEqual(eur.break_even, ("B",))
        self.assertIsNone(usd.percentage)
        self.assertEqual(usd.losses, {"A": -1})
