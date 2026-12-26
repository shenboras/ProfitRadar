"""Report rendering and atomic writing."""
import csv
import io
import os
import shutil
import uuid
from collections.abc import Iterable
from dataclasses import astuple, fields
from decimal import Decimal
from pathlib import Path

from supplierguard.calculation import ReportRow
from supplierguard.errors import ErrorCode, SupplierGuardError

REPORT_FIELDS = tuple(field.name for field in fields(ReportRow))


def render_report(rows: Iterable[ReportRow]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n")
    writer.writerow(REPORT_FIELDS)
    for row in sorted(rows, key=lambda item: item.variant_id):
        # Amounts and percentages already have at most two decimals; this only pads zeros.
        writer.writerow(format(value, ".2f") if isinstance(value, Decimal) else value
                        for value in astuple(row))
    return stream.getvalue()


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
    target = Path(os.path.realpath(path))  # keep a symlinked report a symlink
    temporary = target.with_name(f".supplierguard-{uuid.uuid4().hex}.tmp")
    try:
        if target.exists() and not target.is_file():
            raise SupplierGuardError(ErrorCode.OUTPUT_ACCESS, path)
        try:
            with temporary.open("x", encoding="utf-8", newline="") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if target.exists():
                shutil.copymode(target, temporary)
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.chmod(0o600)  # Windows cannot delete a read-only file
                temporary.unlink()
    except OSError as error:
        raise SupplierGuardError(ErrorCode.OUTPUT_ACCESS, path) from error
