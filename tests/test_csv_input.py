"""Strict CSV parsing and field validation."""
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from supplierguard.csv_input import read_costs, read_store
from supplierguard.errors import ErrorCode, SupplierGuardError

COST_HEADER = "store_id,supplier_id,supplier_sku,unit,pack_size,currency,cost\n"
STORE_HEADER = ("store_id,supplier_id,supplier_sku,unit,pack_size,currency,"
                "variant_id,regular_price,sale_price\n")


class CsvCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "input.csv"

    def costs(self, content: str | bytes):
        self.path.write_bytes(content.encode() if isinstance(content, str) else content)
        return read_costs(self.path).rows

    def store(self, content: str):
        self.path.write_bytes(content.encode())
        return read_store(self.path).rows

    def assert_error(self, code: ErrorCode, action, *args, line=None, field=None) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            action(*args)
        error = caught.exception
        self.assertEqual((error.code, error.line, error.field), (code, line, field))
        self.assertEqual(error.path, self.path)


class FileStructure(CsvCase):
    def test_bom_crlf_quotes_and_leading_zeros(self) -> None:
        body = (COST_HEADER + '"m-01",0a,000Ab_.-,EA,12,GBP,7.5\n').replace("\n", "\r\n")
        for prefix in (b"", b"\xef\xbb\xbf"):
            with self.subTest(prefix=prefix):
                row, = self.costs(prefix + body.encode())
                self.assertEqual(tuple(row.key), ("m-01", "0a", "000Ab_.-"))
                self.assertEqual((row.pack_size, row.cost, row.line), (12, Decimal("7.5"), 2))

    def test_empty_file(self) -> None:
        for content in (b"", b"\xef\xbb\xbf"):
            self.assert_error(ErrorCode.EMPTY_FILE, self.costs, content)

    def test_header_without_rows(self) -> None:
        self.assert_error(ErrorCode.NO_DATA_ROWS, self.costs, COST_HEADER)

    def test_wrong_headers(self) -> None:
        for header in ("supplier_id,store_id,supplier_sku,unit,pack_size,currency,cost\n",
                       COST_HEADER.replace("cost", "Cost"), COST_HEADER.replace(",", ";"),
                       COST_HEADER.replace(",cost", ""), COST_HEADER.replace("cost", "cost,x"),
                       "\n" + COST_HEADER):
            with self.subTest(header=header):
                self.assert_error(ErrorCode.INVALID_HEADER, self.costs,
                                  header + "M,S,1,EA,1,EUR,1\n", line=1)

    def test_wrong_column_count_is_never_skipped(self) -> None:
        good = "M,S,1,EA,1,EUR,1\n"
        for bad in ("M,S,2,EA,1,EUR\n", "M,S,2,EA,1,EUR,1,\n", "\n", "M,S,2,EA,1,EUR,1,50\n"):
            with self.subTest(bad=bad):
                self.assert_error(ErrorCode.COLUMN_COUNT, self.costs,
                                  COST_HEADER + good + bad, line=3)

    def test_malformed_quotes(self) -> None:
        for bad in ('M,S,"1,EA,1,EUR,1\n', 'M,S,"1"x,EA,1,EUR,1\n'):
            with self.subTest(bad=bad):
                self.assert_error(ErrorCode.MALFORMED_CSV, self.costs, COST_HEADER + bad, line=2)

    def test_invalid_utf8_reports_line(self) -> None:
        self.assert_error(ErrorCode.INVALID_ENCODING, self.costs,
                          COST_HEADER.encode() + b"M,\xff,1,EA,1,EUR,1\n", line=2)

    def test_missing_file_and_directory(self) -> None:
        self.assert_error(ErrorCode.INPUT_ACCESS, read_costs, self.path)
        self.path.mkdir()
        self.assert_error(ErrorCode.INPUT_ACCESS, read_costs, self.path)


class Fields(CsvCase):
    def cost_field(self, field: str, value: str):
        values = dict(store_id="M", supplier_id="S", supplier_sku="1", unit="EA",
                      pack_size="1", currency="EUR", cost="1")
        values[field] = value
        return self.costs(COST_HEADER + ",".join(values.values()) + "\n")

    def test_invalid_money(self) -> None:
        for value in ("", "0", "0.00", "-1", "+1", " 1", "1 ", "1e2", "NaN", "Infinity", "1.234",
                      "12345678901", ".5", "5.", "1_000", "٣", "1.2.3", '"1,50"', '"1\n"'):
            with self.subTest(value=value):
                self.assert_error(ErrorCode.INVALID_AMOUNT, self.cost_field, "cost", value,
                                  line=2, field="cost")

    def test_largest_and_smallest_money(self) -> None:
        for value in ("9999999999.99", "0.01"):
            self.assertEqual(self.cost_field("cost", value)[0].cost, Decimal(value))

    def test_invalid_identifiers(self) -> None:
        for field in ("store_id", "supplier_id", "supplier_sku"):
            for value in ("", " A", "A ", "-A", ".A", "_A", "Ş1", "A/B", "A\u0130", '"A\n"', "=A"):
                with self.subTest(field=field, value=value):
                    self.assert_error(ErrorCode.INVALID_IDENTIFIER, self.cost_field, field, value,
                                      line=2, field=field)

    def test_pack_size(self) -> None:
        self.assertEqual(self.cost_field("pack_size", "999999")[0].pack_size, 999999)
        for value in ("", "0", "-1", "1.0", "1000000", "x", " 1", "²"):
            with self.subTest(value=value):
                self.assert_error(ErrorCode.INVALID_PACK_SIZE, self.cost_field, "pack_size",
                                  value, line=2, field="pack_size")

    def test_unit_and_currency(self) -> None:
        for value in ("ea", "KG", ""):
            self.assert_error(ErrorCode.INVALID_UNIT, self.cost_field, "unit", value,
                              line=2, field="unit")
        for value in ("eur", "BGN", ""):
            self.assert_error(ErrorCode.INVALID_CURRENCY, self.cost_field, "currency", value,
                              line=2, field="currency")


class Uniqueness(CsvCase):
    def test_duplicate_key(self) -> None:
        self.assert_error(ErrorCode.DUPLICATE_KEY, self.costs,
                          COST_HEADER + "M,S,1,EA,1,EUR,1\nM,S,1,EA,1,EUR,2\n",
                          line=3, field="supplier_sku")

    def test_case_zeros_and_supplier_distinguish_keys(self) -> None:
        rows = self.costs(COST_HEADER + "".join(
            f"M,{supplier},{sku},EA,1,EUR,1\n"
            for supplier, sku in (("S", "01"), ("S", "1"), ("S", "a"), ("S", "A"), ("T", "1"))))
        self.assertEqual(len(rows), 5)

    def test_mixed_stores(self) -> None:
        self.assert_error(ErrorCode.MIXED_STORES, self.costs,
                          COST_HEADER + "M,S,1,EA,1,EUR,1\nm,S,2,EA,1,EUR,2\n",
                          line=3, field="store_id")


class Store(CsvCase):
    def test_sale_price(self) -> None:
        rows = self.store(STORE_HEADER + "M,S,1,EA,1,EUR,V1,9.90,\nM,S,2,EA,1,EUR,V2,9.90,9.9\n")
        self.assertEqual([row.sale_price for row in rows], [None, Decimal("9.90")])

    def test_invalid_sale_price(self) -> None:
        for value, code in (("9.91", ErrorCode.SALE_ABOVE_REGULAR), ("0", ErrorCode.INVALID_AMOUNT),
                            (" ", ErrorCode.INVALID_AMOUNT)):
            with self.subTest(value=value):
                self.assert_error(code, self.store,
                                  STORE_HEADER + f"M,S,1,EA,1,EUR,V1,9.90,{value}\n",
                                  line=2, field="sale_price")

    def test_duplicate_variant(self) -> None:
        self.assert_error(ErrorCode.DUPLICATE_VARIANT, self.store,
                          STORE_HEADER + "M,S,1,EA,1,EUR,V1,9,\nM,T,1,EA,1,EUR,V1,9,\n",
                          line=3, field="variant_id")


if __name__ == "__main__":
    unittest.main()
