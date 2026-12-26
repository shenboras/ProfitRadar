"""Report rendering and atomic writing."""
import csv
import io
import os
import shutil
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import astuple, dataclass, fields
from decimal import Decimal
from pathlib import Path

from supplierguard.calculation import ReportRow
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.models import StoreRow

REPORT_FIELDS = tuple(field.name for field in fields(ReportRow))
UNLISTED_FIELDS = ("store_line", "variant_id", "supplier_sku")


@dataclass(frozen=True)
class OutputFormat:
    delimiter: str
    decimal_separator: str
    prefix: str


STANDARD = OutputFormat(",", ".", "")
EXCEL_TR = OutputFormat(";", ",", "\ufeff")  # Excel needs the BOM to recognise UTF-8


def render_report(rows: Iterable[ReportRow], style: OutputFormat = STANDARD) -> str:
    ordered = sorted(rows, key=lambda item: item.variant_id)
    return _render_csv(REPORT_FIELDS, (astuple(row) for row in ordered), style)


def render_unlisted(rows: Iterable[StoreRow], style: OutputFormat = STANDARD) -> str:
    """List excluded store variants; their supplier is unknown and is not claimed."""
    ordered = sorted(rows, key=lambda item: item.variant_id)
    return _render_csv(UNLISTED_FIELDS, ((row.line, row.variant_id, row.key.supplier_sku)
                                         for row in ordered), style)


def _render_csv(header: Sequence[str], rows: Iterable[Sequence[object]],
                style: OutputFormat) -> str:
    stream = io.StringIO(newline="")
    stream.write(style.prefix)
    writer = csv.writer(stream, delimiter=style.delimiter, lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(_format_number(value, style) if isinstance(value, Decimal) else value
                        for value in row)
    return stream.getvalue()


def _format_number(value: Decimal, style: OutputFormat) -> str:
    # Amounts and percentages already have at most two decimals; this only pads zeros.
    return format(value, ".2f").replace(".", style.decimal_separator)


def ensure_outputs_differ(first: Path, second: Path) -> None:
    # Names that differ only by letter case are one file on Windows and usually on macOS.
    same_name = os.path.realpath(first).casefold() == os.path.realpath(second).casefold()
    if same_name or _is_same_file(first, second):
        raise SupplierGuardError(ErrorCode.OUTPUTS_ARE_SAME, second)


def ensure_output_is_not_input(output: Path, inputs: Iterable[Path]) -> None:
    for path in inputs:
        if _is_same_file(output, path):
            raise SupplierGuardError(ErrorCode.OUTPUT_IS_INPUT, output)


def _is_same_file(first: Path, second: Path) -> bool:
    try:
        return first.samefile(second)  # also detects hard links and letter-case aliases
    except OSError:  # at least one path does not exist or is unreachable
        return os.path.realpath(first) == os.path.realpath(second)


def write_atomic(path: Path, content: str) -> None:
    """Replace path only after the complete content is safely on disk."""
    write_files([(path, content)])


def write_files(files: Sequence[tuple[Path, str]]) -> None:
    """Replace all files or none: a late failure restores the ones already replaced."""
    temporaries: list[Path] = []
    replaced: list[tuple[Path, Path | None]] = []
    path = files[0][0]
    try:
        try:
            staged = []
            for path, content in files:
                target = Path(os.path.realpath(path))  # keep a symlinked report a symlink
                temporaries.append(_temporary_for(target))
                _stage(path, target, temporaries[-1], content)
                staged.append((path, target, temporaries[-1]))
            for index, (path, target, temporary) in enumerate(staged):
                backup = None
                if index < len(staged) - 1 and target.exists():
                    backup = _temporary_for(target)
                    temporaries.append(backup)
                    shutil.copy2(target, backup)
                os.replace(temporary, target)
                replaced.append((target, backup))
        except BaseException:
            _roll_back(replaced)
            raise
        finally:
            for temporary in temporaries:
                if temporary.exists():
                    temporary.chmod(0o600)  # Windows cannot delete a read-only file
                    temporary.unlink()
    except OSError as error:
        raise SupplierGuardError(ErrorCode.OUTPUT_ACCESS, path) from error


def _temporary_for(target: Path) -> Path:
    return target.with_name(f".supplierguard-{uuid.uuid4().hex}.tmp")


def _stage(path: Path, target: Path, temporary: Path, content: str) -> None:
    if target.exists() and not target.is_file():
        raise SupplierGuardError(ErrorCode.OUTPUT_ACCESS, path)
    with temporary.open("x", encoding="utf-8", newline="") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    if target.exists():
        shutil.copymode(target, temporary)


def _roll_back(replaced: Sequence[tuple[Path, Path | None]]) -> None:
    for target, backup in reversed(replaced):
        if backup is None:
            target.unlink()
        else:
            os.replace(backup, target)
