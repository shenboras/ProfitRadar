import unittest
from datetime import date
from fractions import Fraction

from profitradar.ads import analyze
from profitradar.engine import Order


def order(name: str, sales: int, cost: int, ads: int, currency: str = "EUR") -> Order:
    return Order(name, date.today(), currency, sales, 0, 0, cost, 0, 0, ads, 0)


class AdTests(unittest.TestCase):
    def test_weighted_metrics(self) -> None:
        rows = [order("a", 100, 60, 10), order("b", 50, 20, 20)]
        report = analyze(rows, dict.fromkeys(["a", "b"], ("Search", "A")))["EUR"]
        group, = report.groups
        self.assertEqual(group.roas, 5)
        self.assertEqual(group.spend_per_order, 15)
        self.assertEqual(group.spend_percentage, 20)
        self.assertEqual(group.break_even_multiple, Fraction(15, 7))
        self.assertEqual((group.before_ads, group.contribution), (70, 40))
        self.assertIsNone(report.total.roas)

    def test_unassigned_and_currency(self) -> None:
        rows = [order("a", 20, 10, 5), order("b", 20, 20, 2), order("c", 1, 0, 0, "JPY")]
        reports = analyze(rows, {"a": ("Social", "A"), "c": ("Social", "A")})
        paid, unknown = reports["EUR"].groups
        self.assertEqual(paid.roas, 4)
        self.assertIsNone(unknown.roas)
        self.assertEqual(unknown.contribution, -2)
        self.assertIsNone(unknown.break_even_multiple)
        self.assertIsNone(reports["JPY"].groups[0].roas)
        self.assertEqual(reports["EUR"].total.spend, 7)

    def test_full_refund(self) -> None:
        row = Order("x", date.today(), "EUR", 20, 0, 20, 1, 0, 0, 4, 0)
        group = analyze([row], {"x": ("Search", "A")})["EUR"].groups[0]
        self.assertEqual(group.roas, 0)
        self.assertEqual(group.contribution, -5)
        self.assertIsNone(group.spend_percentage)
        self.assertIsNone(group.break_even_multiple)
