"""Local per-user activation shared by desktop and command line."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .i18n import InputError, translate
from .inputs import regular_file
from .licensing import LIMIT, PUBLIC_KEY, Status, verify


def location() -> Path:
    return Path.home() / ".nexvora" / "profitradar" / "license.prlic"


def read_license(path: Path) -> bytes:
    with regular_file(path) as stream:
        return stream.read(LIMIT + 1)


def check(data: bytes) -> Status:
    try:
        with regular_file(PUBLIC_KEY) as stream:
            public = stream.read(33)
    except OSError:
        return Status("license_config")
    if len(public) != 32:
        return Status("license_config")
    return verify(data, public)


def current() -> Status:
    try:
        return check(read_license(location()))
    except FileNotFoundError:
        return Status("license_free")
    except OSError:
        return Status("license_read")


def activate(source: Path) -> Status:
    data = read_license(source)
    status = check(data)
    if status.key != "license_active":
        raise InputError(status.key)
    target = location()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except OSError:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, target)
        return status
    finally:
        temp.unlink(missing_ok=True)


def remove() -> None:
    location().unlink(missing_ok=True)


def require_owner() -> str:
    status = current()
    if status.key != "license_active" or not status.license:
        raise InputError("license_required")
    return status.license.owner


def describe_status(status: Status, lang: str) -> str:
    text = translate(lang, status.key)
    if status.license:
        item = status.license
        text += f"\n{item.owner}\n{item.start} – {item.end} (UTC)"
    return text
