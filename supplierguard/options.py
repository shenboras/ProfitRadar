"""The report request and validation of its optional text values."""
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from supplierguard.calculation import DEFAULT_THRESHOLDS, Thresholds
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.report import EXCEL_TR, STANDARD, OutputFormat

PREVIOUS_DATE = "--previous-date"
CURRENT_DATE = "--current-date"
COST_UP = "--cost-up-pct"
LOW_MARGIN = "--low-margin-pct"
UNLISTED = "--unlisted-output"
OUTPUT_FORMAT = "--output-format"

_OUTPUT_FORMATS = {"standard": STANDARD, "excel-tr": EXCEL_TR}

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_PERCENT = re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,2})?")


@dataclass(frozen=True)
class ReportRequest:
    """Everything one run needs. Text values are still unvalidated."""
    store: Path
    previous: Path
    current: Path
    output: Path
    mapping: Path | None = None
    unlisted_output: Path | None = None
    output_format: str | None = None
    previous_date: str | None = None
    current_date: str | None = None
    cost_up_pct: str | None = None
    low_margin_pct: str | None = None


def parse_period(previous: str | None, current: str | None,
                 required: bool = False) -> tuple[date, date] | None:
    """Return both effective dates in order, or None when neither is given nor required."""
    if previous is None and current is None and not required:
        return None
    if previous is None or current is None:
        missing = PREVIOUS_DATE if previous is None else CURRENT_DATE
        raise SupplierGuardError(ErrorCode.INCOMPLETE_DATES, field=missing)
    period = _parse_date(previous, PREVIOUS_DATE), _parse_date(current, CURRENT_DATE)
    if period[0] >= period[1]:
        raise SupplierGuardError(ErrorCode.DATE_ORDER, field=PREVIOUS_DATE)
    return period


def parse_thresholds(cost_up: str | None, low_margin: str | None) -> Thresholds:
    cost_up_pct, low_margin_pct = DEFAULT_THRESHOLDS.cost_up_pct, DEFAULT_THRESHOLDS.low_margin_pct
    if cost_up is not None:
        cost_up_pct = _parse_percent(cost_up, ErrorCode.INVALID_COST_UP_PCT, COST_UP)
        if cost_up_pct == 0:  # zero would flag unchanged costs as increases
            raise SupplierGuardError(ErrorCode.INVALID_COST_UP_PCT, field=COST_UP)
    if low_margin is not None:
        low_margin_pct = _parse_percent(low_margin, ErrorCode.INVALID_LOW_MARGIN_PCT, LOW_MARGIN)
        if low_margin_pct >= 100:  # costs are positive, so every margin is below 100
            raise SupplierGuardError(ErrorCode.INVALID_LOW_MARGIN_PCT, field=LOW_MARGIN)
    return Thresholds(cost_up_pct, low_margin_pct)


def parse_output_format(value: str | None) -> OutputFormat:
    if value is None:
        return STANDARD
    if value not in _OUTPUT_FORMATS:
        raise SupplierGuardError(ErrorCode.INVALID_OUTPUT_FORMAT, field=OUTPUT_FORMAT)
    return _OUTPUT_FORMATS[value]


def _parse_date(value: str, option: str) -> date:
    if _DATE.fullmatch(value):  # fromisoformat alone also accepts other ISO spellings
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise SupplierGuardError(ErrorCode.INVALID_DATE, field=option)


def _parse_percent(value: str, code: ErrorCode, option: str) -> Decimal:
    if not _PERCENT.fullmatch(value):
        raise SupplierGuardError(code, field=option)
    return Decimal(value)
