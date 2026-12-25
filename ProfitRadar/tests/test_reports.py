import unittest
from .paid import active_license
from fractions import Fraction

from profitradar.reports import calculate, examples, metrics, percentage, units


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_standard(self) -> None:
        result = calculate("standard", examples("standard"))
        report, = result.reports
        for lang, expected in [("tr", "%15,76"), ("en", "15.76%"), ("bg", "15,76%")]:
            self.assertEqual(metrics(report, lang)["rate"], expected)

    def test_shopify(self) -> None:
        costs = calculate("cost", examples("cost"))
        self.assertEqual([p.product_cost for p in costs.purchases], [4500, 1250, 1400])
        full = calculate("full", examples("full"))
        self.assertEqual([r.contribution for r in full.reports], [2700, 1000])

    def test_precision(self) -> None:
        self.assertEqual(units(-1, 3, "bg"), "-0,001")
        self.assertEqual(units(123, 0, "en"), "123")
        self.assertEqual(percentage(None, "bg"), "неопределен")
        self.assertEqual(percentage(Fraction(-1, 3), "en"), "-0.33%")
