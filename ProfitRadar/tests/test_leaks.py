import unittest
from datetime import date
from dataclasses import replace

from profitradar.engine import Order
from profitradar.leaks import detect
from profitradar.products import Item


def order(key: str, day: int, cost: int) -> Order:
    return Order(key, date(2026, 1, day), "EUR", 1000, 0, 0, cost, 0, 0, 0, 0)


class LeakTests(unittest.TestCase):
    def test_accounting(self):
        a = replace(order("a", 14, 500), refund=300, ads=400)
        result = detect([a, order("c", 13, 1000), order("b", 9, 1300)], 7)
        self.assertEqual(result["total"], 500)
        b, row = result["losses"]
        self.assertEqual((b["id"], row["largest"]), ("b", "product_cost"))
        self.assertEqual(row["decisive"], ["product_cost", "ads", "refund"])
        self.assertEqual(sum(row["factors"].values()) - row["revenue"], row["loss"])
        self.assertIsNone(result["comparison"])

    def test_periods(self):
        rows = [order("a", 1, 500), order("b", 7, 500), order("c", 8, 1200), order("d", 14, 1000)]
        result = detect(rows, 7)
        self.assertEqual(result["comparison"]["marginChange"], -6000)
        self.assertEqual(result["comparison"]["count"], 2)
        self.assertIsNone(detect(rows[1:], 7)["comparison"])
        self.assertIsNone(detect([rows[0], replace(rows[-1], refund=1000)], 7)["comparison"]["marginChange"])

    def test_cost_volume(self):
        rows = [order("a", 1, 200), order("b", 7, 200), order("c", 14, 600)]
        items = {"a": [Item("A", 2, 500, 100)], "b": [Item("A", 1, 500, 200)],
                 "c": [Item("A", 3, 500, 200), Item("B", 1, 100, 30)]}
        self.assertEqual(detect(rows, 7, items)["costs"],
                         [dict(sku="A", units=3, old=133, current=200, impact=200)])

    def test_scope(self):
        a = order("a", 1, 1)
        for rows in ([], [a, a], [a, replace(a, order_id="b", currency="USD")]):
            with self.assertRaises(ValueError):
                detect(rows, 7)
