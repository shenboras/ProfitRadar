"""Exact key matching between the three tables."""
import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.matching import match_tables
from supplierguard.models import CostRow, Key, StoreRow, Table


class Matching(unittest.TestCase):
    def setUp(self) -> None:
        keys = [Key("M", "S", "01"), Key("M", "S", "1"), Key("M", "T", "1")]
        self.store = [StoreRow(key, "EA", 6, "GBP", i + 2, f"v{i}", Decimal(20), None)
                      for i, key in enumerate(keys)]
        self.previous = [CostRow(key, "EA", 6, "GBP", i + 2, Decimal(i + 1))
                         for i, key in enumerate(keys)]
        self.current = [replace(row, cost=row.cost + 10) for row in self.previous]

    def match(self):
        return match_tables(Table(Path("store"), tuple(self.store)),
                            Table(Path("previous"), tuple(self.previous)),
                            Table(Path("current"), tuple(self.current)))

    def assert_error(self, code: ErrorCode, path: str, line: int | None, field: str) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            self.match()
        error = caught.exception
        self.assertEqual((error.code, error.path, error.line, error.field),
                         (code, Path(path), line, field))

    def test_order_is_irrelevant(self) -> None:
        expected = sorted(self.match(), key=lambda row: row.variant_id)
        self.previous.reverse()
        self.current.append(self.current.pop(0))
        self.assertEqual(sorted(self.match(), key=lambda row: row.variant_id), expected)
        self.assertEqual([(r.previous_cost, r.current_cost) for r in expected],
                         [(1, 11), (2, 12), (3, 13)])

    def test_missing_key(self) -> None:
        for name in ("previous", "current"):
            with self.subTest(name=name):
                removed = getattr(self, name).pop()
                self.assert_error(ErrorCode.MISSING_KEY, name, None, "supplier_sku")
                getattr(self, name).append(removed)

    def test_extra_key(self) -> None:
        self.store.pop()
        self.assert_error(ErrorCode.UNKNOWN_KEY, "previous", 4, "supplier_sku")

    def test_pack_mismatch(self) -> None:
        self.current[1] = replace(self.current[1], pack_size=12)
        self.assert_error(ErrorCode.PACK_MISMATCH, "current", 3, "pack_size")

    def test_currency_mismatch_between_files(self) -> None:
        self.previous[2] = replace(self.previous[2], currency="EUR")
        self.assert_error(ErrorCode.CURRENCY_MISMATCH, "previous", 4, "currency")

    def test_consistent_but_mixed_currencies(self) -> None:
        for rows in (self.store, self.previous, self.current):
            rows[2] = replace(rows[2], currency="EUR")
        self.assert_error(ErrorCode.MIXED_CURRENCIES, "store", 4, "currency")

    def test_keys_are_checked_before_attributes(self) -> None:
        self.previous[0] = replace(self.previous[0], currency="EUR")
        self.current.pop()
        self.assert_error(ErrorCode.MISSING_KEY, "current", None, "supplier_sku")


if __name__ == "__main__":
    unittest.main()
