"""Local file and CSV resource limits shared by importers."""

import csv
import errno
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from io import TextIOWrapper
from pathlib import Path
from typing import BinaryIO, TextIO

from .i18n import InputError

MAX_BYTES = 128 * 1024 * 1024
MAX_RECORD = 256 * 1024
MAX_ROWS = 250_000
MAX_COLUMNS = 512
MAX_ID = 256


@contextmanager
def regular_file(path: Path) -> Iterator[BinaryIO]:
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(errno.EINVAL, "Regular file required", str(path))
        with os.fdopen(fd, "rb", closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)


@contextmanager
def csv_file(path: Path) -> Iterator[TextIO]:
    with regular_file(path) as source:
        if os.fstat(source.fileno()).st_size > MAX_BYTES:
            raise InputError("file_limit", path.name, MAX_BYTES)
        with TextIOWrapper(source, encoding="utf-8-sig", newline="") as text:
            yield text


class Records:
    """Limit physical reads and cumulative size of quoted multiline records."""

    def __init__(self, stream: TextIO) -> None:
        self.stream = stream
        self.reader = csv.reader(self._lines(), strict=True)
        self.count = 0
        self.remaining = MAX_RECORD

    @property
    def line_num(self) -> int:
        return self.reader.line_num

    def _lines(self) -> Iterator[str]:
        while line := self.stream.readline(self.remaining + 1):
            self.remaining -= len(line)
            if self.remaining < 0:
                raise InputError("record_limit", MAX_RECORD)
            yield line

    def __iter__(self) -> Iterator[list[str]]:
        return self

    def __next__(self) -> list[str]:
        self.remaining = MAX_RECORD
        row = next(self.reader)
        if self.count > MAX_ROWS:
            raise InputError("row_limit", MAX_ROWS)
        if len(row) > MAX_COLUMNS:
            raise InputError("column_limit", MAX_COLUMNS)
        self.count += 1
        return row
