"""Strict CSV reading and per-file validation."""
import csv
import io
import re
from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal
from pathlib import Path

from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.models import CostRow, FileMapping, Key, StoreRow, SupplierRow, Table

COMMON_FIELDS = ("store_id", "supplier_id", "supplier_sku", "unit", "pack_size", "currency")
STORE_FIELDS = (*COMMON_FIELDS, "variant_id", "regular_price", "sale_price")
COST_FIELDS = (*COMMON_FIELDS, "cost")
CURRENCIES = frozenset({"EUR", "USD", "TRY", "GBP"})
UNIT = "EA"

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_PACK_SIZE = re.compile(r"0*([1-9][0-9]{0,5})")  # 1-999999; leading zeros add nothing
# Only the declared decimal separator is accepted, so "1.250" is never guessed.
_AMOUNTS = {".": re.compile(r"[0-9]{1,10}(?:\.[0-9]{1,2})?"),
            ",": re.compile(r"[0-9]{1,10}(?:,[0-9]{1,2})?")}


class Record:
    """One raw CSV row that reports precise locations for invalid fields."""

    def __init__(self, path: Path, line: int, values: Mapping[str, str],
                 labels: Mapping[str, str], decimal_separator: str = ".") -> None:
        self.path = path
        self.line = line
        self.values = values
        self.labels = labels  # field -> name the user knows it by, when different
        self.decimal_separator = decimal_separator

    def error(self, code: ErrorCode, field: str) -> SupplierGuardError:
        return SupplierGuardError(code, self.path, self.line, self.labels.get(field, field))

    def identifier(self, field: str) -> str:
        value = self.values[field]
        if not _IDENTIFIER.fullmatch(value):
            raise self.error(ErrorCode.INVALID_IDENTIFIER, field)
        return value

    def unit(self) -> str:
        if self.values["unit"] != UNIT:
            raise self.error(ErrorCode.INVALID_UNIT, "unit")
        return UNIT

    def pack_size(self) -> int:
        match = _PACK_SIZE.fullmatch(self.values["pack_size"])
        if match is None:
            raise self.error(ErrorCode.INVALID_PACK_SIZE, "pack_size")
        return int(match[1])

    def currency(self) -> str:
        value = self.values["currency"]
        if value not in CURRENCIES:
            raise self.error(ErrorCode.INVALID_CURRENCY, "currency")
        return value

    def amount(self, field: str) -> Decimal:
        value = self.values[field]
        if not _AMOUNTS[self.decimal_separator].fullmatch(value):
            raise self.error(ErrorCode.INVALID_AMOUNT, field)
        amount = Decimal(value.replace(self.decimal_separator, "."))
        if amount == 0:
            raise self.error(ErrorCode.INVALID_AMOUNT, field)
        return amount

    def key(self) -> Key:
        return Key(self.identifier("store_id"), self.identifier("supplier_id"),
                   self.identifier("supplier_sku"))

    def check_constant(self, field: str) -> None:
        """Validate a fixed value given for one of the common fields."""
        checks = {"unit": self.unit, "pack_size": self.pack_size, "currency": self.currency}
        if field in checks:
            checks[field]()
        else:
            self.identifier(field)


def read_store(path: Path, mapping: FileMapping | None = None) -> Table[StoreRow]:
    records, skipped = _read_records(path, STORE_FIELDS, mapping)
    rows = tuple(_store_row(record) for record in records)
    _check_store_and_keys(path, rows)
    seen: dict[str, int] = {}
    for row in rows:
        first_line = seen.setdefault(row.variant_id, row.line)
        if first_line != row.line:
            raise SupplierGuardError(ErrorCode.DUPLICATE_VARIANT, path, row.line, "variant_id",
                                     other_line=first_line)
    return Table(path, rows, skipped)


def read_costs(path: Path, mapping: FileMapping | None = None) -> Table[CostRow]:
    records, skipped = _read_records(path, COST_FIELDS, mapping)
    rows = tuple(_cost_row(record) for record in records)
    _check_store_and_keys(path, rows)
    return Table(path, rows, skipped)


def _store_row(record: Record) -> StoreRow:
    key, unit = record.key(), record.unit()
    pack_size, currency = record.pack_size(), record.currency()
    variant_id = record.identifier("variant_id")
    regular_price, sale_price = (_compare_prices if "price" in record.values
                                 else _shelf_prices)(record)
    return StoreRow(key, unit, pack_size, currency, record.line,
                    variant_id, regular_price, sale_price)


def _shelf_prices(record: Record) -> tuple[Decimal, Decimal | None]:
    regular_price = record.amount("regular_price")
    sale_price = record.amount("sale_price") if record.values["sale_price"] else None
    if sale_price is not None and sale_price > regular_price:
        raise record.error(ErrorCode.SALE_ABOVE_REGULAR, "sale_price")
    return regular_price, sale_price


def _compare_prices(record: Record) -> tuple[Decimal, Decimal | None]:
    """Convert a current price and an optional pre-discount price (Shopify style)."""
    price = record.amount("price")
    if not record.values["compare_at_price"]:
        return price, None
    compare_at = record.amount("compare_at_price")
    if compare_at < price:  # usually means that both columns were mapped the wrong way round
        raise record.error(ErrorCode.COMPARE_BELOW_PRICE, "compare_at_price")
    return (price, None) if compare_at == price else (compare_at, price)


def _cost_row(record: Record) -> CostRow:
    return CostRow(record.key(), record.unit(), record.pack_size(), record.currency(),
                   record.line, record.amount("cost"))


def _check_store_and_keys(path: Path, rows: Sequence[SupplierRow]) -> None:
    first = rows[0]
    seen: dict[Key, int] = {}
    for row in rows:
        if row.key.store_id != first.key.store_id:
            raise SupplierGuardError(ErrorCode.MIXED_STORES, path, row.line, "store_id",
                                     other_line=first.line)
        first_line = seen.setdefault(row.key, row.line)
        if first_line != row.line:
            raise SupplierGuardError(ErrorCode.DUPLICATE_KEY, path, row.line, "supplier_sku",
                                     other_line=first_line)


def _read_records(path: Path, fields: tuple[str, ...],
                  mapping: FileMapping | None) -> tuple[list[Record], int]:
    """Return records keyed by field and the number of explicitly permitted skips."""
    header, rows = read_rows(path, mapping.delimiter if mapping else ",")
    if mapping is None:
        if tuple(header) != fields:
            raise SupplierGuardError(ErrorCode.INVALID_HEADER, path, 1)
        return [Record(path, line, dict(zip(fields, values)), {}) for line, values in rows], 0
    positions = _find_columns(path, header, mapping.columns)
    records = []
    skipped = 0
    for line, values in rows:
        mapped = {field: values[position] for field, position in positions.items()}
        if mapping.skip_empty_rows and not any(mapped.values()):
            skipped += 1
        else:
            records.append(Record(path, line, {**mapping.constants, **mapped}, mapping.columns,
                                  mapping.decimal_separator))
    if not records:
        raise SupplierGuardError(ErrorCode.NO_DATA_ROWS, path)
    return records, skipped


def _find_columns(path: Path, header: list[str], columns: Mapping[str, str]) -> dict[str, int]:
    for column in columns.values():
        if header.count(column) != 1:
            code = ErrorCode.COLUMN_REPEATED if column in header else ErrorCode.COLUMN_NOT_FOUND
            raise SupplierGuardError(code, path, 1, column)
    return {field: header.index(column) for field, column in columns.items()}


def read_rows(path: Path, delimiter: str) -> tuple[list[str], Iterator[tuple[int, list[str]]]]:
    """Return the header and at least one data row, each as wide as the header."""
    rows = _parse_rows(path, _read_text(path), delimiter)
    _, header = next(rows, (0, None))
    if header is None:
        raise SupplierGuardError(ErrorCode.EMPTY_FILE, path)
    return header, _data_rows(path, rows, len(header))


def _data_rows(path: Path, rows: Iterator[tuple[int, list[str]]],
               width: int) -> Iterator[tuple[int, list[str]]]:
    has_rows = False
    for line, values in rows:
        has_rows = True
        if len(values) != width:
            raise SupplierGuardError(ErrorCode.COLUMN_COUNT, path, line)
        yield line, values
    if not has_rows:
        raise SupplierGuardError(ErrorCode.NO_DATA_ROWS, path)


def _read_text(path: Path) -> str:
    try:
        content = path.read_bytes()
    except OSError as error:
        raise SupplierGuardError(ErrorCode.INPUT_ACCESS, path) from error
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        line = error.object[:error.start].count(b"\n") + 1
        raise SupplierGuardError(ErrorCode.INVALID_ENCODING, path, line) from error


def _parse_rows(path: Path, text: str, delimiter: str) -> Iterator[tuple[int, list[str]]]:
    """Yield every physical record, including blank ones, with its first line number."""
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    while True:
        line = reader.line_num + 1
        try:
            values = next(reader)
        except StopIteration:
            return
        except csv.Error as error:
            raise SupplierGuardError(ErrorCode.MALFORMED_CSV, path, line) from error
        yield line, values
