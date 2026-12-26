"""Loading and validation of the explicit column mapping file."""
from pathlib import Path

from supplierguard.csv_input import COMMON_FIELDS, Record, read_rows
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.models import ColumnMapping, FileMapping

MAPPING_HEADER = ("file", "field", "column", "value")
SKIP_FIELD = "skip_empty_rows"
# Setting -> accepted words and their meaning. Words avoid quoting problems in CSV editors.
_FORMATS = {
    "delimiter": {"comma": ",", "semicolon": ";"},
    "decimal_separator": {"dot": ".", "comma": ","},
}
_SHELF_PRICES = ("regular_price", "sale_price")
_COMPARE_PRICES = ("price", "compare_at_price")
_ALLOWED = {
    "store": frozenset({*COMMON_FIELDS, "variant_id", *_SHELF_PRICES, *_COMPARE_PRICES,
                        SKIP_FIELD, *_FORMATS}),
    "supplier": frozenset({*COMMON_FIELDS, "cost", *_FORMATS}),
}
_CONSTANT_FIELDS = frozenset(COMMON_FIELDS) - {"supplier_sku"}

# (file, field) -> (line, column, value)
_Entries = dict[tuple[str, str], tuple[int, str, str]]


def load_mapping(path: Path) -> ColumnMapping:
    entries = _read_entries(path)
    prices = _price_fields(path, entries)
    return ColumnMapping(
        store=_file_mapping(path, entries, "store", (*COMMON_FIELDS, "variant_id", *prices)),
        supplier=_file_mapping(path, entries, "supplier", (*COMMON_FIELDS, "cost")))


def _read_entries(path: Path) -> _Entries:
    header, rows = read_rows(path, ",")
    if header == [";".join(MAPPING_HEADER)]:  # the same fixed header, saved by Turkish Excel
        header, rows = read_rows(path, ";")
    if tuple(header) != MAPPING_HEADER:
        raise SupplierGuardError(ErrorCode.INVALID_HEADER, path, 1)
    entries: _Entries = {}
    for line, (file, field, column, value) in rows:
        if file not in _ALLOWED:
            raise SupplierGuardError(ErrorCode.MAPPING_UNKNOWN_FIELD, path, line, "file")
        if field not in _ALLOWED[file]:
            raise SupplierGuardError(ErrorCode.MAPPING_UNKNOWN_FIELD, path, line, "field")
        name = f"{file}.{field}"
        if (file, field) in entries:
            raise SupplierGuardError(ErrorCode.MAPPING_DUPLICATE_FIELD, path, line, name,
                                     other_line=entries[file, field][0])
        _check_source(path, line, name, field, column, value)
        entries[file, field] = line, column, value
    return entries


def _check_source(path: Path, line: int, name: str, field: str, column: str, value: str) -> None:
    if field == SKIP_FIELD:
        if column or value not in ("yes", "no"):
            raise SupplierGuardError(ErrorCode.MAPPING_SKIP_OPTION, path, line, name)
        return
    if field in _FORMATS:
        if column or value not in _FORMATS[field]:
            raise SupplierGuardError(ErrorCode.MAPPING_FORMAT_OPTION, path, line, name)
        return
    if bool(column) == bool(value):
        raise SupplierGuardError(ErrorCode.MAPPING_SOURCE, path, line, name)
    if value and field not in _CONSTANT_FIELDS:
        raise SupplierGuardError(ErrorCode.MAPPING_CONSTANT, path, line, name)


def _price_fields(path: Path, entries: _Entries) -> tuple[str, str]:
    """Return the single price style in use; mixing both would be ambiguous."""
    shelf = [entries["store", field][0] for field in _SHELF_PRICES if ("store", field) in entries]
    compare = [entries["store", field][0] for field in _COMPARE_PRICES
               if ("store", field) in entries]
    if shelf and compare:
        line = max(shelf + compare)
        field = next(field for (file, field), entry in entries.items() if entry[0] == line)
        raise SupplierGuardError(ErrorCode.MAPPING_PRICE_STYLE, path, line, f"store.{field}")
    return _COMPARE_PRICES if compare else _SHELF_PRICES


def _file_mapping(path: Path, entries: _Entries, file: str,
                  required: tuple[str, ...]) -> FileMapping:
    columns: dict[str, str] = {}
    constants: dict[str, str] = {}
    for field in required:
        if (file, field) not in entries:
            raise SupplierGuardError(ErrorCode.MAPPING_MISSING_FIELD, path,
                                     field=f"{file}.{field}")
        line, column, value = entries[file, field]
        if column:
            columns[field] = column
        else:
            Record(path, line, {field: value}, {field: f"{file}.{field}"}).check_constant(field)
            constants[field] = value
    skip = _setting(entries, file, SKIP_FIELD, "no") == "yes"
    delimiter = _FORMATS["delimiter"][_setting(entries, file, "delimiter", "comma")]
    decimal = _FORMATS["decimal_separator"][_setting(entries, file, "decimal_separator", "dot")]
    return FileMapping(columns, constants, skip, delimiter, decimal)


def _setting(entries: _Entries, file: str, field: str, default: str) -> str:
    return entries[file, field][2] if (file, field) in entries else default
