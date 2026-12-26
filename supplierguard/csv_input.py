"""Strict CSV reading and per-file validation."""
import csv
import io
import re
from collections.abc import Iterator, Sequence
from decimal import Decimal
from pathlib import Path

from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.models import CostRow, Key, StoreRow, SupplierRow, Table

COMMON_FIELDS = ("store_id", "supplier_id", "supplier_sku", "unit", "pack_size", "currency")
STORE_FIELDS = (*COMMON_FIELDS, "variant_id", "regular_price", "sale_price")
COST_FIELDS = (*COMMON_FIELDS, "cost")
CURRENCIES = frozenset({"EUR", "USD", "TRY", "GBP"})
UNIT = "EA"

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_PACK_SIZE = re.compile(r"0*([1-9][0-9]{0,5})")  # 1-999999; leading zeros add nothing
_AMOUNT = re.compile(r"[0-9]{1,10}(?:\.[0-9]{1,2})?")


class _Record:
    """One raw CSV row that reports precise locations for invalid fields."""

    def __init__(self, path: Path, line: int, values: dict[str, str]) -> None:
        self.path = path
        self.line = line
        self.values = values

    def error(self, code: ErrorCode, field: str) -> SupplierGuardError:
        return SupplierGuardError(code, self.path, self.line, field)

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
        if not _AMOUNT.fullmatch(value) or Decimal(value) == 0:
            raise self.error(ErrorCode.INVALID_AMOUNT, field)
        return Decimal(value)

    def key(self) -> Key:
        return Key(self.identifier("store_id"), self.identifier("supplier_id"),
                   self.identifier("supplier_sku"))


def read_store(path: Path) -> Table[StoreRow]:
    rows = tuple(_store_row(record) for record in _read_records(path, STORE_FIELDS))
    _check_store_and_keys(path, rows)
    seen: dict[str, int] = {}
    for row in rows:
        first_line = seen.setdefault(row.variant_id, row.line)
        if first_line != row.line:
            raise SupplierGuardError(ErrorCode.DUPLICATE_VARIANT, path, row.line, "variant_id",
                                     other_line=first_line)
    return Table(path, rows)


def read_costs(path: Path) -> Table[CostRow]:
    rows = tuple(_cost_row(record) for record in _read_records(path, COST_FIELDS))
    _check_store_and_keys(path, rows)
    return Table(path, rows)


def _store_row(record: _Record) -> StoreRow:
    key, unit = record.key(), record.unit()
    pack_size, currency = record.pack_size(), record.currency()
    variant_id = record.identifier("variant_id")
    regular_price = record.amount("regular_price")
    sale_price = record.amount("sale_price") if record.values["sale_price"] else None
    if sale_price is not None and sale_price > regular_price:
        raise record.error(ErrorCode.SALE_ABOVE_REGULAR, "sale_price")
    return StoreRow(key, unit, pack_size, currency, record.line,
                    variant_id, regular_price, sale_price)


def _cost_row(record: _Record) -> CostRow:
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


def _read_records(path: Path, fields: tuple[str, ...]) -> Iterator[_Record]:
    rows = _parse_rows(path, _read_text(path))
    _, header = next(rows, (0, None))
    if header is None:
        raise SupplierGuardError(ErrorCode.EMPTY_FILE, path)
    if tuple(header) != fields:
        raise SupplierGuardError(ErrorCode.INVALID_HEADER, path, 1)
    has_rows = False
    for line, values in rows:
        has_rows = True
        if len(values) != len(fields):
            raise SupplierGuardError(ErrorCode.COLUMN_COUNT, path, line)
        yield _Record(path, line, dict(zip(fields, values)))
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


def _parse_rows(path: Path, text: str) -> Iterator[tuple[int, list[str]]]:
    """Yield every physical record, including blank ones, with its first line number."""
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    while True:
        line = reader.line_num + 1
        try:
            values = next(reader)
        except StopIteration:
            return
        except csv.Error as error:
            raise SupplierGuardError(ErrorCode.MALFORMED_CSV, path, line) from error
        yield line, values
