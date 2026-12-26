"""v0.2 explicit Turkish Excel format: semicolons and decimal commas."""
import contextlib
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
MAPPING = (EXAMPLES / "mapping.csv").read_bytes().decode("utf-8").replace("\r\n", "\n")


class ExcelCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.mapping_path = self.folder / "mapping.csv"
        self.input_path = self.folder / "input.csv"

    def load(self, *extra: str, delimiter: str = ",", bom: bool = False):
        content = MAPPING + "".join(line + "\n" for line in extra)
        self.mapping_path.write_text(content.replace(",", delimiter), newline="",
                                     encoding="utf-8-sig" if bom else "utf-8")
        return load_mapping(self.mapping_path)

    def assert_error(self, code: ErrorCode, action, *args, line=None, field=None) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            action(*args)
        error = caught.exception
        self.assertEqual((error.code, error.line, error.field), (code, line, field))


class MappingOptions(ExcelCase):
    def test_defaults(self) -> None:
        mapping = self.load()
        for file in (mapping.store, mapping.supplier):
            self.assertEqual((file.delimiter, file.decimal_separator), (",", "."))

    def test_options_belong_to_one_file(self) -> None:
        mapping = self.load("supplier,delimiter,,semicolon", "supplier,decimal_separator,,comma",
                            "store,delimiter,,comma", "store,decimal_separator,,dot")
        self.assertEqual((mapping.supplier.delimiter, mapping.supplier.decimal_separator),
                         (";", ","))
        self.assertEqual((mapping.store.delimiter, mapping.store.decimal_separator), (",", "."))

    def test_invalid_options(self) -> None:
        for field in ("delimiter", "decimal_separator"):
            for column, value in (("", ""), ("", "tab"), ("", ";"), ("", "Comma"), ("X", ""),
                                  ("X", "comma")):
                with self.subTest(field=field, column=column, value=value):
                    self.assert_error(ErrorCode.MAPPING_FORMAT_OPTION, self.load,
                                      f"store,{field},{column},{value}",
                                      line=19, field=f"store.{field}")
        self.assert_error(ErrorCode.MAPPING_FORMAT_OPTION, self.load,
                          "store,decimal_separator,,semicolon",
                          line=19, field="store.decimal_separator")

    def test_mapping_saved_by_turkish_excel(self) -> None:
        self.assertEqual(self.load(delimiter=";", bom=True), self.load())
        self.assert_error(ErrorCode.MAPPING_DUPLICATE_FIELD,
                          lambda: self.load("store,price,X,", delimiter=";"),
                          line=19, field="store.price")

    def test_other_mapping_headers_are_not_guessed(self) -> None:
        for header in ("file\tfield\tcolumn\tvalue", "file;field;value;column",
                       "file; field; column; value", "file;field;column;value;"):
            with self.subTest(header=header):
                self.mapping_path.write_text(header + "\nstore;price;X;\n", encoding="utf-8")
                self.assert_error(ErrorCode.INVALID_HEADER, load_mapping, self.mapping_path,
                                  line=1)


class Amounts(ExcelCase):
    def cost(self, value: str, decimal: str) -> Decimal:
        mapping = self.load("supplier,delimiter,,semicolon",
                            f"supplier,decimal_separator,,{decimal}")
        self.input_path.write_bytes(f"Stok Kodu;Birim Fiyat\nA;{value}\n".encode())
        row, = read_costs(self.input_path, mapping.supplier).rows
        return row.cost

    def test_decimal_comma(self) -> None:
        for value, expected in (("12,50", "12.50"), ("12,5", "12.5"), ("1250", "1250"),
                                ("0,01", "0.01"), ("9999999999,99", "9999999999.99"),
                                ('"12,50"', "12.50")):
            with self.subTest(value=value):
                self.assertEqual(self.cost(value, "comma"), Decimal(expected))

    def test_ambiguous_or_grouped_amounts_stop(self) -> None:
        for value in ("1.250", "12.50", "1.250,00", "1 250,00", "1,250", "1,250.00", "12,",
                      ",50", "12,5,0", "0,00", "-1,5", "₺12,50", "12,50 TL", "1,2E+3", ""):
            with self.subTest(value=value):
                self.assert_error(ErrorCode.INVALID_AMOUNT, self.cost, value, "comma",
                                  line=2, field="Birim Fiyat")

    def test_comma_is_rejected_when_dot_is_declared(self) -> None:
        self.assertEqual(self.cost("12.50", "dot"), Decimal("12.50"))
        for value in ("12,50", "1,250", "1.250"):
            with self.subTest(value=value):
                self.assert_error(ErrorCode.INVALID_AMOUNT, self.cost, value, "dot",
                                  line=2, field="Birim Fiyat")

    def test_store_prices_and_quoted_commas(self) -> None:
        mapping = self.load("store,decimal_separator,,comma")
        self.input_path.write_bytes(b'Variant SKU,Variant Price,Variant Compare At Price\n'
                                    b'A,"80,50","100,00"\n')
        row, = read_store(self.input_path, mapping.store).rows
        self.assertEqual((row.regular_price, row.sale_price), (Decimal("100"), Decimal("80.5")))


class Delimiter(ExcelCase):
    def test_wrong_delimiter_is_not_guessed(self) -> None:
        for option, content in (("semicolon", "Stok Kodu,Birim Fiyat\nA,1\n"),
                                ("comma", "Stok Kodu;Birim Fiyat\nA;1\n")):
            with self.subTest(option=option):
                mapping = self.load(f"supplier,delimiter,,{option}")
                self.input_path.write_bytes(content.encode())
                self.assert_error(ErrorCode.COLUMN_NOT_FOUND, read_costs, self.input_path,
                                  mapping.supplier, line=1, field="Stok Kodu")

    def test_unquoted_decimal_comma_in_comma_file_stops(self) -> None:
        mapping = self.load("supplier,decimal_separator,,comma")
        self.input_path.write_bytes(b"Stok Kodu,Birim Fiyat\nA,12,50\n")
        self.assert_error(ErrorCode.COLUMN_COUNT, read_costs, self.input_path, mapping.supplier,
                          line=2)

    def test_v01_format_never_accepts_semicolons(self) -> None:
        self.input_path.write_bytes(
            b"store_id;supplier_id;supplier_sku;unit;pack_size;currency;cost\nM;S;1;EA;1;TRY;1\n")
        self.assert_error(ErrorCode.INVALID_HEADER, read_costs, self.input_path, line=1)


class Example(ExcelCase):
    def run_example(self, suffix: str, output: Path) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = main(["--store", str(EXAMPLES / "store_export.csv"),
                         "--previous", str(EXAMPLES / f"supplier_previous{suffix}.csv"),
                         "--current", str(EXAMPLES / f"supplier_current{suffix}.csv"),
                         "--mapping", str(EXAMPLES / f"mapping{suffix}.csv"),
                         "--previous-date", "2026-11-01", "--current-date", "2026-12-01",
                         "--output", str(output)])
        return code, err.getvalue()

    def test_excel_example_gives_the_same_report(self) -> None:
        plain, excel = self.folder / "plain.csv", self.folder / "excel.csv"
        self.assertEqual(self.run_example("", plain), (0, ""))
        self.assertEqual(self.run_example("_excel", excel), (0, ""))
        self.assertEqual(excel.read_bytes(), plain.read_bytes())


if __name__ == "__main__":
    unittest.main()
