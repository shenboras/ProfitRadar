import unittest
from io import StringIO
from unittest.mock import patch

from profitradar.i18n import InputError
from profitradar.inputs import Records
from profitradar.reader import load_orders, parse_amount, read_orders
from profitradar.reports import calculate, examples
from profitradar.tables import identifier
from .test_reader import HEADER, ROW, SAMPLE


class InputTests(unittest.TestCase):
    def test_size(self) -> None:
        with patch("profitradar.inputs.MAX_BYTES", 10):
            for mode in ("full", "standard"):
                with self.assertRaisesRegex(InputError, "bayt"):
                    calculate(mode, examples(mode))

    def test_count(self) -> None:
        with patch("profitradar.inputs.MAX_ROWS", 1):
            self.assertEqual(len(read_orders(StringIO(HEADER + "\n" + ROW))), 1)
            with self.assertRaisesRegex(InputError, "veri satırı"):
                load_orders(SAMPLE)

    def test_record(self) -> None:
        with patch("profitradar.inputs.MAX_RECORD", 8):
            self.assertEqual(list(Records(StringIO('"ab\ncd"\n'))), [["ab\ncd"]])
            with self.assertRaises(InputError):
                list(Records(StringIO('"ab\ncde"\n')))

    def test_fields(self) -> None:
        with self.assertRaises(InputError):
            parse_amount("1" * 33, 2, "ads")
        with self.assertRaises(InputError):
            identifier("x" * 257, "sku")
        with self.assertRaises(InputError):
            next(Records(StringIO("," * 512)))

    def test_exact_decimal_syntax(self) -> None:
        for value in ("1.", ".1", "١", "+1", "2e3", "1.0.1", "1_000", "1.２"):
            with self.subTest(value=value), self.assertRaises(InputError):
                parse_amount(value, 2, "sales")
        for value, digits, expected in [("001", 2, 100), ("7", 0, 7), ("4.02", 3, 4020)]:
            self.assertEqual(parse_amount(value, digits, "sales"), expected)
