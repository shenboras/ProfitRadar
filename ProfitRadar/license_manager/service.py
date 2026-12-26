"""Local publisher workspace. The existing sales table stays authoritative."""

import os
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator

from profitradar.licensing import License, verify
from tools.issuer import unlock_bytes
from tools.sales import ensure_sales, generate, quote


def save(path: Path, data: bytes) -> None:
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as output:
        output.write(data)


class Workspace:
    def __init__(self, path: Path, password: bytes, *, initialize: bool = False):
        self.encrypted_key = path.read_bytes()
        self.key = unlock_bytes(self.encrypted_key, password)
        self.public = self.key.public_key().public_bytes_raw()
        self.path = path.resolve().with_suffix(".sales.sqlite3")
        if initialize:
            save(self.path, b"")
        with self.connect() as db:
            if initialize:
                ensure_sales(db)
            db.execute("CREATE TABLE IF NOT EXISTS manager_customers "
                       "(customer TEXT PRIMARY KEY, owner TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO manager_customers "
                       "SELECT customer,owner FROM sales ORDER BY rowid DESC")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if self.path.is_symlink() or not self.path.is_file():
            raise ValueError("Satış kaydı bulunamadı. Önce yedeği kontrol edin.")
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)) as db, db:
            db.row_factory = sqlite3.Row
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='sales'").fetchone():
                if db.execute("SELECT 1 FROM sales WHERE issuer IS NOT ? LIMIT 1",
                              (self.public,)).fetchone():
                    raise ValueError("Kayıt başka bir yayıncıya ait.")
            yield db

    def register(self, customer: str, owner: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", customer):
            raise ValueError("Müşteri kodunda Latin harfi, rakam, nokta, _ veya - kullanın.")
        if not owner.strip() or not owner.isprintable() or len(owner) > 48:
            raise ValueError("Ad 1–48 yazdırılabilir karakter olmalı.")
        with self.connect() as db:
            try:
                db.execute("INSERT INTO manager_customers VALUES (?,?)", (customer, owner))
            except sqlite3.IntegrityError as error:
                raise ValueError("Bu müşteri kodu zaten kayıtlı.") from error

    def customers(self) -> dict[str, str]:
        with self.connect() as db:
            return dict(db.execute("SELECT customer,owner FROM manager_customers ORDER BY customer"))

    def history(self) -> list[sqlite3.Row]:
        with self.connect() as db:
            return db.execute("SELECT reference,customer,owner,offer,start,expiry,amount "
                              "FROM sales ORDER BY rowid DESC").fetchall()

    def preview(self, customer: str, plan: str, start: date) -> License:
        owner = self.customers().get(customer)
        if not owner:
            raise ValueError("Önce müşteri seçin.")
        with self.connect() as db:
            return quote(db, customer, owner, plan, start)

    def issue(self, customer: str, reference: str, plan: str, expected: License, paid: int) -> bytes:
        with self.connect() as db:
            if db.execute("SELECT 1 FROM sales WHERE reference=?", (reference,)).fetchone():
                raise ValueError("Bu işlem kayıtlı. Geçmişten lisansı kaydedin.")
        if self.preview(customer, plan, expected.start) != expected:
            raise ValueError("Teklif değişti. Yeniden kontrol edin.")
        return generate(self.key, self.path, customer, reference, expected.owner, plan,
                        expected.start, paid, expected=expected)[1]

    def recover(self, reference: str) -> bytes:
        with self.connect() as db:
            row = db.execute("SELECT signed,owner,start,expiry,offer FROM sales WHERE reference=?",
                             (reference,)).fetchone()
            if row:
                license = verify(row[0], self.public).license
                if license and (license.owner, license.start.isoformat(),
                                license.end.isoformat(), license.offer) == tuple(row)[1:]:
                    return row[0]
            raise ValueError("İmzalı kayıt doğrulanamadı.")

    def backup(self, target: Path) -> None:
        with self.connect() as db:
            save(target, b"")
            with closing(sqlite3.connect(target)) as destination:
                db.backup(destination)
