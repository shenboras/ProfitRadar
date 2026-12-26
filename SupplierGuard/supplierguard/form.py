"""Rules of the window's form, kept free of tkinter so they can be tested alone."""
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from supplierguard import messages
from supplierguard.errors import SupplierGuardError
from supplierguard.options import ReportRequest, parse_period, parse_thresholds

_DATE = re.compile(r"([0-9]{1,2})\.([0-9]{1,2})\.([0-9]{4})")
_REQUIRED_FILES = ("store", "previous", "current")


@dataclass(frozen=True)
class FormValues:
    """Exactly what the user sees in the form."""
    store: str
    previous: str
    current: str
    mapping: str
    previous_date: str
    current_date: str
    cost_up: str
    low_margin: str
    excel: bool
    other_suppliers: bool


class FormError(Exception):
    """A problem to show next to the form, already in Turkish."""


def build_request(values: FormValues, output: Path) -> ReportRequest:
    missing = [messages.FORM_LABELS[name] for name in _REQUIRED_FILES
               if not getattr(values, name).strip()]
    if missing:
        raise FormError(messages.FORM_MISSING_FILES.format(names=", ".join(missing)))
    mapping = _optional_path(values.mapping)
    if values.other_suppliers and mapping is None:
        raise FormError(messages.FORM_NEEDS_MAPPING.format(name=messages.FORM_LABELS["mapping"]))
    previous_date, current_date = _parse_dates(values, required=mapping is not None)
    cost_up = _parse_percent(values.cost_up, "cost_up")
    low_margin = _parse_percent(values.low_margin, "low_margin")
    return ReportRequest(
        store=Path(values.store), previous=Path(values.previous), current=Path(values.current),
        output=output, mapping=mapping,
        unlisted_output=unlisted_path_for(output) if values.other_suppliers else None,
        output_format="excel-tr" if values.excel else "standard",
        previous_date=previous_date, current_date=current_date,
        cost_up_pct=cost_up, low_margin_pct=low_margin)


def unlisted_path_for(output: Path) -> Path:
    return output.with_name(f"{output.stem}-disarida-kalanlar.csv")


def _optional_path(value: str) -> Path | None:
    return Path(value) if value.strip() else None


def _parse_dates(values: FormValues, required: bool) -> tuple[str | None, str | None]:
    previous, current = values.previous_date.strip(), values.current_date.strip()
    if not previous and not current and not required:
        return None, None
    iso = _to_iso(previous, "previous_date"), _to_iso(current, "current_date")
    try:
        parse_period(*iso)
    except SupplierGuardError as error:
        raise FormError(messages.MESSAGES[error.code]) from error
    return iso


def _to_iso(value: str, name: str) -> str:
    match = _DATE.fullmatch(value)
    if match:
        day, month, year = (int(part) for part in match.groups())
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            pass
    raise FormError(messages.FORM_INVALID_DATE.format(name=messages.FORM_LABELS[name]))


def _parse_percent(value: str, name: str) -> str:
    # Thresholds stay below 1000, so a comma can only be a decimal separator here.
    text = value.strip().replace(",", ".")
    try:
        parse_thresholds(text if name == "cost_up" else None,
                         text if name == "low_margin" else None)
    except SupplierGuardError as error:
        raise FormError(messages.FORM_INVALID_PERCENT[name].format(
            name=messages.FORM_LABELS[name])) from error
    return text
