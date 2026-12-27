"""Read named CSV columns and attach source locations to validation errors."""

import csv
from collections.abc import Callable
from pathlib import Path

from .i18n import InputError
from .inputs import MAX_ID, Records, csv_file
from .reader import PRECISION


def read_table(path: Path, required: set[str], consume: Callable[[dict[str, str]], None],
               *, optional: frozenset[str] = frozenset()) -> None:
    with csv_file(path) as stream:
        reader = Records(stream)
        try:
            header = [name.strip() for name in next(reader, [])]
            if missing := required.difference(header):
                raise InputError("columns", ', '.join(sorted(missing)))
            if len(header) != len(set(header)):
                raise InputError("duplicate_column")
            indexes = [(i, key) for i, key in enumerate(header) if key in required or key in optional]
            for row in reader:
                if len(row) != len(header):
                    raise InputError("mismatch")
                consume({key: row[i].strip() for i, key in indexes})
            if reader.line_num == 1:
                raise InputError("no_rows")
        except UnicodeDecodeError:
            raise InputError("utf", path.name) from None
        except (csv.Error, ValueError) as error:
            raise InputError("location", path.name, max(1, reader.line_num), error) from error


def precision(currency: str) -> int:
    if currency not in PRECISION:
        raise InputError("currency_error", repr(currency))
    return PRECISION[currency]


def identifier(value: str, field: str) -> str:
    if len(value) > MAX_ID:
        raise InputError("field_limit", field, MAX_ID)
    if not value or not value.isprintable():
        raise InputError("identifier", field)
    return value
