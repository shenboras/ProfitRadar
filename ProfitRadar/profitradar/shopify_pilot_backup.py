"""Versioned, verified snapshots for the local Shopify order pilot."""

from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile, rmtree
import sqlite3
from tempfile import mkdtemp
from zoneinfo import ZoneInfo


_DATABASE = "shopify-test-orders.sqlite"
_COSTS = "ProfitRadar-SKU-Maliyetleri.csv"
_EXPENSES = "ProfitRadar-Siparis-Giderleri.csv"
_MANIFEST = "manifest.json"


@dataclass(frozen=True)
class PilotFiles:
    database: Path
    costs: Path
    expenses: Path

    @classmethod
    def in_directory(cls, directory):
        directory = Path(directory)
        return cls(directory / _DATABASE, directory / _COSTS, directory / _EXPENSES)

    @classmethod
    def in_workspace(cls, workspace):
        workspace = Path(workspace)
        files = cls.in_directory(workspace)
        return cls(workspace / ".shopify-order-pilot" / _DATABASE, files.costs, files.expenses)


def _readonly(database):
    return sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)


def _verify_database(database):
    with closing(_readonly(database)) as db:
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("Sipariş veritabanı bütünlük kontrolünden geçmedi.")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shopify_test_order'").fetchone() is None:
            raise ValueError("Yedekte ProfitRadar sipariş tablosu bulunamadı.")


def _digest(path):
    with path.open("rb") as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
        return digest.hexdigest()


def _new_directory(root, prefix):
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return Path(mkdtemp(prefix=f"{prefix}-{stamp}-", dir=root))


def create_backup(files, root, *, timezone):
    ZoneInfo(timezone)
    folder = _new_directory(root, "pilot")
    target = PilotFiles.in_directory(folder)
    try:
        sources = (files.costs, files.expenses)
        revisions = [(_digest(path) if path.is_file() else None) for path in sources]
        with closing(_readonly(files.database)) as source, closing(sqlite3.connect(target.database)) as destination:
            source.backup(destination)
        _verify_database(target.database)
        hashes = {_DATABASE: _digest(target.database)}
        for source, destination, expected in zip(sources, (target.costs, target.expenses), revisions, strict=True):
            if expected is not None:
                copyfile(source, destination)
                if _digest(destination) != expected or _digest(source) != expected:
                    raise ValueError("Maliyet veya gider CSV’si yedek alınırken değişti. Yeniden deneyin.")
                hashes[destination.name] = expected
            elif source.exists():
                raise ValueError("Maliyet veya gider kaynağı yedek alınırken değişti. Yeniden deneyin.")
        payload = dict(version=1, timezone=timezone, files=hashes)
        (folder / _MANIFEST).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return folder
    except BaseException:
        rmtree(folder)
        raise


def restore_backup(backup, root):
    backup = Path(backup).resolve()
    payload = json.loads((backup / _MANIFEST).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or type(payload.get("version")) is not int or payload["version"] != 1:
        raise ValueError("Yedek biçimi desteklenmiyor.")
    timezone = payload.get("timezone")
    if not isinstance(timezone, str):
        raise ValueError("Yedekte mağaza saat dilimi eksik.")
    ZoneInfo(timezone)
    hashes = payload.get("files")
    if not isinstance(hashes, dict) or _DATABASE not in hashes or hashes.keys() - {_DATABASE, _COSTS, _EXPENSES}:
        raise ValueError("Yedek dosya listesi geçersiz.")

    target = _new_directory(root, "geri-yukleme")
    try:
        for name, expected in hashes.items():
            source = backup / name
            if not source.is_file() or source.is_symlink():
                raise ValueError(f"Yedek dosyası bulunamadı: {name}")
            destination = target / name
            copyfile(source, destination)
            if _digest(destination) != expected:
                raise ValueError(f"Yedek dosyası bütünlük kontrolünden geçmedi: {name}")
        files = PilotFiles.in_directory(target)
        _verify_database(files.database)
        return files, timezone
    except BaseException:
        rmtree(target)
        raise
