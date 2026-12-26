"""Stable error codes. User-facing texts live in messages.py."""
from enum import StrEnum
from pathlib import Path


class ErrorCode(StrEnum):
    INVALID_ARGUMENTS = "INVALID_ARGUMENTS"
    INVALID_DATE = "INVALID_DATE"
    INCOMPLETE_DATES = "INCOMPLETE_DATES"
    DATE_ORDER = "DATE_ORDER"
    INVALID_COST_UP_PCT = "INVALID_COST_UP_PCT"
    INVALID_LOW_MARGIN_PCT = "INVALID_LOW_MARGIN_PCT"
    OUTPUT_IS_INPUT = "OUTPUT_IS_INPUT"
    INPUT_ACCESS = "INPUT_ACCESS"
    OUTPUT_ACCESS = "OUTPUT_ACCESS"
    INVALID_ENCODING = "INVALID_ENCODING"
    EMPTY_FILE = "EMPTY_FILE"
    INVALID_HEADER = "INVALID_HEADER"
    NO_DATA_ROWS = "NO_DATA_ROWS"
    MALFORMED_CSV = "MALFORMED_CSV"
    COLUMN_COUNT = "COLUMN_COUNT"
    INVALID_IDENTIFIER = "INVALID_IDENTIFIER"
    INVALID_UNIT = "INVALID_UNIT"
    INVALID_PACK_SIZE = "INVALID_PACK_SIZE"
    INVALID_CURRENCY = "INVALID_CURRENCY"
    INVALID_AMOUNT = "INVALID_AMOUNT"
    SALE_ABOVE_REGULAR = "SALE_ABOVE_REGULAR"
    MIXED_STORES = "MIXED_STORES"
    DUPLICATE_KEY = "DUPLICATE_KEY"
    DUPLICATE_VARIANT = "DUPLICATE_VARIANT"
    MISSING_KEY = "MISSING_KEY"
    UNKNOWN_KEY = "UNKNOWN_KEY"
    UNIT_MISMATCH = "UNIT_MISMATCH"
    PACK_MISMATCH = "PACK_MISMATCH"
    CURRENCY_MISMATCH = "CURRENCY_MISMATCH"
    MIXED_CURRENCIES = "MIXED_CURRENCIES"
    INTERRUPTED = "INTERRUPTED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class SupplierGuardError(Exception):
    """An expected failure. Never carries values read from customer rows."""

    def __init__(self, code: ErrorCode, path: Path | None = None, line: int | None = None,
                 field: str | None = None, *, other_path: Path | None = None,
                 other_line: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.path = path
        self.line = line
        self.field = field
        self.other_path = other_path
        self.other_line = other_line
