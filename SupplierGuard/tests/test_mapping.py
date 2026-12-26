"""v0.2 explicit column mapping, checked with synthetic Shopify-style files."""
import contextlib
import csv
import io
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from supplierguard.cli import main
from supplierguard.csv_input import read_costs, read_store
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.mapping import load_mapping

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "shopify"
DATES = ("--previous-date", "2026-11-01", "--current-date", "2026-12-01")
COMMON = "store_id,supplier_id,supplier_sku,unit,pack_size,currency"
# The example files rewritten by hand in the v0.1 format.
CANONICAL = {
    "store": f"{COMMON},variant_id,regular_price,sale_price\n" + "".join(
        f"ORNEK-MAGAZA,TEDARIKCI-1,{sku},EA,1,TRY,{sku},{prices}\n" for sku, prices in (
            ("KUPA-001", "100.00,80.00"), ("KUPA-002", "100.00,"), ("LAMBA-01", "249.90,"),
            ("0042", "59.50,"), ("TEPSI.S", "60.00,45.00"), ("TEPSI.L", "75.00,"))),
    "previous": f"{COMMON},cost\n" + "".join(
        f"ORNEK-MAGAZA,TEDARIKCI-1,{sku},EA,1,TRY,{cost}\n" for sku, cost in (
            ("0042", "50"), ("KUPA-001", "60"), ("KUPA-002", "60"), ("LAMBA-01", "180"),
            ("TEPSI.S", "40"), ("TEPSI.L", "40"))),
    "current": f"{COMMON},cost\n" + "".join(
        f"ORNEK-MAGAZA,TEDARIKCI-1,{sku},EA,1,TRY,{cost}\n" for sku, cost in (
            ("0042", "49"), ("KUPA-001", "66"), ("KUPA-002", "66"), ("LAMBA-01", "180"),
            ("TEPSI.S", "41.99"), ("TEPSI.L", "42"))),
}


class MappingCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.mapping_path = self.folder / "mapping.csv"
        self.input_path = self.folder / "input.csv"
        with (EXAMPLES / "mapping.csv").open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.reader(stream))

    def set_row(self, file: str, field: str, *replacement: str) -> None:
        """Replace one mapping row, or remove it when no replacement is given."""
        index, = (i for i, row in enumerate(self.rows) if row[:2] == [file, field])
        self.rows[index:index + 1] = [list(replacement)] if replacement else []

    def load(self):
        with self.mapping_path.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows(self.rows)
        return load_mapping(self.mapping_path)

    def assert_error(self, code: ErrorCode, action, *args, line=None, field=None) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            action(*args)
        error = caught.exception
        self.assertEqual((error.code, error.line, error.field), (code, line, field))


class MappingFile(MappingCase):
    def test_example_is_valid(self) -> None:
        mapping = self.load()
        self.assertEqual(mapping.store.columns["price"], "Variant Price")
        self.assertEqual(mapping.supplier.constants["currency"], "TRY")
        self.assertTrue(mapping.store.skip_empty_rows)
        self.assertFalse(mapping.supplier.skip_empty_rows)

    def test_unknown_file_and_field(self) -> None:
        for row in (["shop", "price", "X", ""], ["store", "cost", "X", ""],
                    ["supplier", "variant_id", "X", ""], ["store", "Price", "X", ""],
                    ["supplier", "skip_empty_rows", "", "yes"]):
            with self.subTest(row=row):
                self.rows.append(row)
                self.assert_error(ErrorCode.MAPPING_UNKNOWN_FIELD, self.load,
                                  line=len(self.rows), field="field" if row[0] != "shop" else "file")
                self.rows.pop()

    def test_duplicate_field(self) -> None:
        self.rows.append(["store", "price", "Variant SKU", ""])
        self.assert_error(ErrorCode.MAPPING_DUPLICATE_FIELD, self.load,
                          line=len(self.rows), field="store.price")

    def test_exactly_one_source(self) -> None:
        for column, value in (("", ""), ("Vendor", "TEDARIKCI-1")):
            with self.subTest(column=column):
                self.rows[2] = ["store", "supplier_id", column, value]
                self.assert_error(ErrorCode.MAPPING_SOURCE, self.load,
                                  line=3, field="store.supplier_id")

    def test_identities_and_amounts_cannot_be_constant(self) -> None:
        for file, field in (("store", "supplier_sku"), ("store", "variant_id"),
                            ("store", "price"), ("supplier", "cost")):
            with self.subTest(field=field):
                saved = [list(row) for row in self.rows]
                self.set_row(file, field, file, field, "", "1")
                line = self.rows.index([file, field, "", "1"]) + 1
                self.assert_error(ErrorCode.MAPPING_CONSTANT, self.load,
                                  line=line, field=f"{file}.{field}")
                self.rows = saved

    def test_constants_are_validated(self) -> None:
        for field, value, code in (
                ("store_id", "MAĞAZA", ErrorCode.INVALID_IDENTIFIER),
                ("unit", "Adet", ErrorCode.INVALID_UNIT),
                ("pack_size", "0", ErrorCode.INVALID_PACK_SIZE),
                ("currency", "TL", ErrorCode.INVALID_CURRENCY)):
            with self.subTest(field=field):
                saved = [list(row) for row in self.rows]
                self.set_row("supplier", field, "supplier", field, "", value)
                line = self.rows.index(["supplier", field, "", value]) + 1
                self.assert_error(code, self.load, line=line, field=f"supplier.{field}")
                self.rows = saved

    def test_skip_option_must_be_explicit(self) -> None:
        for column, value in (("", "evet"), ("", ""), ("Handle", ""), ("Handle", "yes")):
            with self.subTest(column=column, value=value):
                self.set_row("store", "skip_empty_rows", "store", "skip_empty_rows", column, value)
                self.assert_error(ErrorCode.MAPPING_SKIP_OPTION, self.load,
                                  line=11, field="store.skip_empty_rows")

    def test_every_field_is_required(self) -> None:
        for file, field in [tuple(row[:2]) for row in self.rows[1:]]:
            if field == "skip_empty_rows":
                continue
            with self.subTest(file=file, field=field):
                saved = [list(row) for row in self.rows]
                self.set_row(file, field)
                self.assert_error(ErrorCode.MAPPING_MISSING_FIELD, self.load,
                                  field=f"{file}.{field}")
                self.rows = saved

    def test_price_styles_cannot_be_mixed(self) -> None:
        self.rows.append(["store", "regular_price", "Variant Price", ""])
        self.assert_error(ErrorCode.MAPPING_PRICE_STYLE, self.load,
                          line=len(self.rows), field="store.regular_price")

    def test_structure_is_strict(self) -> None:
        self.rows[0] = ["file", "field", "value", "column"]
        self.assert_error(ErrorCode.INVALID_HEADER, self.load, line=1)


class MappedInput(MappingCase):
    def store(self, header: str, *lines: str):
        self.input_path.write_bytes("\n".join([header, *lines, ""]).encode())
        return read_store(self.input_path, self.load().store)

    def prices(self, price: str, compare: str) -> tuple[Decimal, Decimal | None]:
        row, = self.store("Variant SKU,Variant Price,Variant Compare At Price",
                          f"A,{price},{compare}").rows
        return row.regular_price, row.sale_price

    def test_shopify_price_meaning(self) -> None:
        self.assertEqual(self.prices("80", ""), (80, None))
        self.assertEqual(self.prices("80", "100"), (100, 80))
        self.assertEqual(self.prices("80", "80.00"), (80, None))

    def test_compare_price_below_price_stops(self) -> None:
        self.assert_error(ErrorCode.COMPARE_BELOW_PRICE, self.prices, "100", "80",
                          line=2, field="Variant Compare At Price")

    def test_errors_name_the_source_column(self) -> None:
        self.assert_error(ErrorCode.INVALID_AMOUNT, self.prices, "", "", line=2,
                          field="Variant Price")
        self.assert_error(ErrorCode.INVALID_AMOUNT, self.prices, "80", "0.00", line=2,
                          field="Variant Compare At Price")

    def test_regular_and_sale_columns(self) -> None:
        self.set_row("store", "price", "store", "regular_price", "Regular price", "")
        self.set_row("store", "compare_at_price", "store", "sale_price", "Sale price", "")
        rows = self.store("Sale price,Variant SKU,Regular price", ",A,10", "8,B,10").rows
        self.assertEqual([(row.regular_price, row.sale_price) for row in rows],
                         [(10, None), (10, 8)])

    def test_missing_and_repeated_columns(self) -> None:
        self.assert_error(ErrorCode.COLUMN_NOT_FOUND, self.store,
                          "Variant SKU,variant price,Variant Compare At Price", "A,1,",
                          line=1, field="Variant Price")
        self.assert_error(ErrorCode.COLUMN_REPEATED, self.store,
                          "Variant SKU,Variant Price,Variant Price,Variant Compare At Price",
                          "A,1,2,", line=1, field="Variant Price")

    def test_only_fully_empty_mapped_rows_are_skipped_and_counted(self) -> None:
        header = "Handle,Variant SKU,Variant Price,Variant Compare At Price"
        table = self.store(header, "h,A,1,", "h,,,", "h,B,2,", "h,,,")
        self.assertEqual(([row.line for row in table.rows], table.skipped_rows), ([2, 4], 2))
        for line, code, field in (
                ("h,,1,", ErrorCode.INVALID_IDENTIFIER, "Variant SKU"),
                ("h,C,,", ErrorCode.INVALID_AMOUNT, "Variant Price"),
                ("h,,,5", ErrorCode.INVALID_IDENTIFIER, "Variant SKU"),
                ("h,,, ", ErrorCode.INVALID_IDENTIFIER, "Variant SKU"),
                ("h,,", ErrorCode.COLUMN_COUNT, None), ("", ErrorCode.COLUMN_COUNT, None)):
            with self.subTest(line=line):
                self.assert_error(code, self.store, header, "h,A,1,", line, line=3, field=field)

    def test_empty_rows_stop_without_permission(self) -> None:
        header = "Variant SKU,Variant Price,Variant Compare At Price"
        for option in ((), ("store", "skip_empty_rows", "", "no")):
            with self.subTest(option=option):
                saved = [list(row) for row in self.rows]
                self.set_row("store", "skip_empty_rows", *option)
                self.assert_error(ErrorCode.INVALID_IDENTIFIER, self.store, header, "A,1,", ",,",
                                  line=3, field="Variant SKU")
                self.rows = saved

    def test_only_empty_rows_is_an_error(self) -> None:
        self.assert_error(ErrorCode.NO_DATA_ROWS, self.store,
                          "Variant SKU,Variant Price,Variant Compare At Price", ",,")

    def test_supplier_cost_is_never_skipped(self) -> None:
        self.input_path.write_bytes("Stok Kodu,Birim Fiyat\nA,1\n,\n".encode())
        self.assert_error(ErrorCode.INVALID_IDENTIFIER, read_costs, self.input_path,
                          self.load().supplier, line=3, field="Stok Kodu")

    def test_constants_come_from_columns_when_mapped(self) -> None:
        self.set_row("supplier", "pack_size", "supplier", "pack_size", "Koli", "")
        self.input_path.write_bytes("Koli,Stok Kodu,Birim Fiyat\n6,A,1\n12,B,2\n".encode())
        rows = read_costs(self.input_path, self.load().supplier).rows
        self.assertEqual([row.pack_size for row in rows], [6, 12])


class CommandLine(MappingCase):
    def run_main(self, files: dict[str, Path], *extra: str) -> tuple[int, str, str]:
        arguments = [part for name, path in files.items() for part in (f"--{name}", str(path))]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*arguments, *extra])
        return code, out.getvalue(), err.getvalue()

    def example(self, output: Path) -> dict[str, Path]:
        return {"store": EXAMPLES / "store_export.csv",
                "previous": EXAMPLES / "supplier_previous.csv",
                "current": EXAMPLES / "supplier_current.csv", "output": output}

    def test_example_equals_the_v01_format(self) -> None:
        mapped, plain = self.folder / "mapped.csv", self.folder / "plain.csv"
        files = {"output": plain}
        for name, content in CANONICAL.items():
            files[name] = self.folder / f"{name}.csv"
            files[name].write_bytes(content.encode())
        self.assertEqual(self.run_main(files)[0], 0)
        code, out, err = self.run_main(self.example(mapped), "--mapping",
                                       str(EXAMPLES / "mapping.csv"), *DATES)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(mapped.read_bytes(), plain.read_bytes())
        self.assertIn("2 satır", out)
        statuses = [line.rsplit(",", 1)[1] for line in
                    mapped.read_text(encoding="utf-8").splitlines()[1:]]
        self.assertEqual(statuses, ["LOW_MARGIN", "COST_UP|LOW_MARGIN", "COST_UP", "OK",
                                    "COST_UP", "LOW_MARGIN"])

    def test_dates_are_required_with_mapping(self) -> None:
        output = self.folder / "report.csv"
        code, _, err = self.run_main(self.example(output), "--mapping",
                                     str(EXAMPLES / "mapping.csv"))
        self.assertEqual(code, 2)
        self.assertIn("INCOMPLETE_DATES", err)
        self.assertFalse(output.exists())

    def test_output_cannot_replace_the_mapping(self) -> None:
        self.load()
        before = self.mapping_path.read_bytes()
        code, _, err = self.run_main(self.example(self.mapping_path), "--mapping",
                                     str(self.mapping_path), *DATES)
        self.assertEqual(code, 2)
        self.assertIn("OUTPUT_IS_INPUT", err)
        self.assertEqual(self.mapping_path.read_bytes(), before)

    def test_missing_mapping_file(self) -> None:
        code, _, err = self.run_main(self.example(self.folder / "r.csv"), "--mapping",
                                     str(self.folder / "none.csv"), *DATES)
        self.assertEqual(code, 1)
        self.assertIn("INPUT_ACCESS", err)


if __name__ == "__main__":
    unittest.main()
