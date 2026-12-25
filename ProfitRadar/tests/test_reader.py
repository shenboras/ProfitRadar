import unittest
from fractions import Fraction
from io import StringIO
from pathlib import Path

from profitradar.engine import summarize
from profitradar.reader import load_orders, read_orders

SAMPLE = Path(__file__).resolve().parents[1] / "examples/orders.csv"
HEADER, ROW, *_ = SAMPLE.read_text().splitlines()


def read_one(row: str) -> int:
    return read_orders(StringIO(f"{HEADER}\n{row}"))[0].sales


class ReaderTests(unittest.TestCase):
    def test_sample(self) -> None:
        report, = summarize(load_orders(SAMPLE))
        self.assertEqual((report.currency, report.count), ("EUR", 6))
        self.assertEqual((report.net_sales, report.expenses, report.contribution),
                         (42500, 35800, 6700))
        self.assertEqual(report.percentage, Fraction(268, 17))
        self.assertEqual(report.losses, {"A-1002": -300, "A-1004": -1700})
        self.assertEqual(sum(report.losses.values()), -2000)
        self.assertEqual(report.break_even, ("A-1006",))

    def test_precision(self) -> None:
        for value, expected in [("EUR,0.1", 10), ("JPY,100", 100), ("KWD,1.001", 1001)]:
            self.assertEqual(read_one(ROW.replace("EUR,100", value)), expected)

    def test_invalid_rows(self) -> None:
        for old, new, message in [
            ("A-1001", "", "order_id"), ("12-01", "02-30", "tarih"),
            ("EUR", "ZZZ", "para birimi"), (",45,", ",,", "product_cost"),
            (",45,", ",-1,", "negatif"), (",45,", ",1.234,", "ondalık"),
            (",45,", ",NaN,", "sayı"), (",0,45", ",106,45", "iade"),
            ("EUR,100", "JPY,1.0", "ondalık"), (",15,0", ",15", "alan"),
            (",15,0", ",15,0,0", "alan"),
        ]:
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, "Satır 2.*" + message):
                read_one(ROW.replace(old, new))

    def test_invalid_files(self) -> None:
        for data in ["", HEADER, "bad\n" + ROW, f"{HEADER}\n{ROW}\n{ROW}", HEADER + '\n"bad']:
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_orders(StringIO(data))
