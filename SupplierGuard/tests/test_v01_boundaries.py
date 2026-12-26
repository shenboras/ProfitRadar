"""Boundary checks derived directly from docs/V01.md."""
import os
import string
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest import mock

from supplierguard.csv_input import read_costs, read_store
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.report import write_atomic

COMMON = ("store_id", "supplier_id", "supplier_sku", "unit", "pack_size", "currency")
STORE_FIELDS = (*COMMON, "variant_id", "regular_price", "sale_price")
COST_FIELDS = (*COMMON, "cost")
IDENTIFIERS = ("store_id", "variant_id", "supplier_id", "supplier_sku")
VALID = {"store_id": "M", "supplier_id": "S", "supplier_sku": "1", "unit": "EA",
         "pack_size": "1", "currency": "EUR", "variant_id": "V", "regular_price": "9",
         "sale_price": "", "cost": "1"}
FIRST = frozenset(string.ascii_letters + string.digits)
FOLLOWING = FIRST | frozenset("._-")
# Look-alikes: Turkish letters, Cyrillic A, Kelvin sign, fullwidth A and 1, Arabic-Indic 3,
# superscript 2, combining accent, non-breaking hyphen, en dash, no-break and zero-width space.
NON_ASCII = "şŞıİğç\u0410\u212a\uff21\uff11\u0663\u00b2\u0301\u2011\u2013\u00a0\u200b"


class TemporaryFolderCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "input.csv"

    def read(self, fields: tuple[str, ...], **changes: str):
        """Read one fully quoted row so every character reaches field validation."""
        values = {**VALID, **changes}
        quoted = ('"' + values[field].replace('"', '""') + '"' for field in fields)
        self.path.write_bytes((",".join(fields) + "\n" + ",".join(quoted) + "\n").encode())
        row, = (read_store if fields == STORE_FIELDS else read_costs)(self.path).rows
        return row


class Identifiers(TemporaryFolderCase):
    def assert_identifier(self, field: str, value: str, valid: bool) -> None:
        with self.subTest(field=field, value=value):
            if valid:
                row = self.read(STORE_FIELDS, **{field: value})
                actual = row.variant_id if field == "variant_id" else getattr(row.key, field)
                self.assertEqual(actual, value)
                return
            with self.assertRaises(SupplierGuardError) as caught:
                self.read(STORE_FIELDS, **{field: value})
            error = caught.exception
            self.assertEqual((error.code, error.line, error.field),
                             (ErrorCode.INVALID_IDENTIFIER, 2, field))

    def test_first_character(self) -> None:
        for field in IDENTIFIERS:
            for character in [chr(code) for code in range(128)] + list(NON_ASCII):
                self.assert_identifier(field, character, character in FIRST)

    def test_following_and_last_character(self) -> None:
        for field in IDENTIFIERS:
            for character in [chr(code) for code in range(128)] + list(NON_ASCII):
                self.assert_identifier(field, f"0{character}z", character in FOLLOWING)
                self.assert_identifier(field, f"A{character}", character in FOLLOWING)

    def test_empty_and_preserved_text(self) -> None:
        for field in IDENTIFIERS:
            self.assert_identifier(field, "", False)
            for value in ("000", "007aB", "a.-_", "A" * 1000):
                self.assert_identifier(field, value, True)


class UnnecessaryRestrictions(TemporaryFolderCase):
    def test_pack_size_limits_the_number_not_its_leading_zeros(self) -> None:
        for value, expected in (("000001", 1), ("0000001", 1), ("0000999999", 999999),
                                ("0" * 5000 + "12", 12)):
            with self.subTest(length=len(value)):
                self.assertEqual(self.read(COST_FIELDS, pack_size=value).pack_size, expected)
        for value in ("0000000", "0" * 5000, "01000000", "9" * 5000):
            with self.subTest(length=len(value)):
                with self.assertRaises(SupplierGuardError) as caught:
                    self.read(COST_FIELDS, pack_size=value)
                self.assertEqual(caught.exception.code, ErrorCode.INVALID_PACK_SIZE)

    def test_amount_accepts_zero_to_two_decimals(self) -> None:
        for value in ("7", "7.5", "7.50", "9999999999", "0000000001.05"):
            with self.subTest(value=value):
                self.assertEqual(self.read(COST_FIELDS, cost=value).cost, Decimal(value))

    def test_sale_price_may_equal_regular_price(self) -> None:
        row = self.read(STORE_FIELDS, regular_price="9.9", sale_price="9.90")
        self.assertEqual(row.sale_price, row.regular_price)

    def test_line_endings_and_missing_final_newline(self) -> None:
        for ending in ("\n", "\r\n", "\r"):
            for final in ("", ending):
                with self.subTest(ending=ending, final=final):
                    lines = [",".join(COST_FIELDS), "M,S,1,EA,1,EUR,1", "M,S,2,EA,1,EUR,1"]
                    self.path.write_bytes((ending.join(lines) + final).encode())
                    self.assertEqual([row.line for row in read_costs(self.path).rows], [2, 3])


class ReadOnlyReport(TemporaryFolderCase):
    def test_no_temporary_file_when_undeletable_if_read_only(self) -> None:
        """Simulate Windows: read-only files can be neither replaced nor deleted."""
        output = self.folder / "report.csv"
        output.write_bytes(b"keep")
        output.chmod(0o444)
        self.addCleanup(output.chmod, 0o644)
        real_unlink = Path.unlink

        def unlink(path: Path, missing_ok: bool = False) -> None:
            if path.exists() and not path.stat().st_mode & 0o200:
                raise PermissionError
            real_unlink(path, missing_ok=missing_ok)

        with mock.patch("supplierguard.report.os.replace", side_effect=PermissionError), \
                mock.patch.object(Path, "unlink", unlink):
            with self.assertRaises(SupplierGuardError) as caught:
                write_atomic(output, "new")
        self.assertEqual(caught.exception.code, ErrorCode.OUTPUT_ACCESS)
        self.assertEqual(output.read_bytes(), b"keep")
        self.assertEqual(os.listdir(self.folder), ["report.csv"])


if __name__ == "__main__":
    unittest.main()
