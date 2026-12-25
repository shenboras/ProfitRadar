"""Issuer-only offline order book. No billing or automatic renewals."""

import os
import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from profitradar.licensing import License
from profitradar.plans import FREE_DAYS, LAUNCH_LIMIT, OFFERS, last_day


def generate(key: Ed25519PrivateKey, ledger: Path, customer: str, reference: str,
             owner: str, plan: str, start: date, paid_eur: int,
             *, expected: License | None = None) -> tuple[str, bytes]:
    """Issue once per reference. Repeating the same request recovers the signed file."""
    if plan not in ("pro", "trial", "pilot"):
        raise ValueError("Geçersiz plan")
    for value in (customer, reference):
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value):
            raise ValueError("Geçersiz müşteri veya işlem kodu")
    if ledger.is_symlink():
        raise ValueError("Geçersiz kayıt yolu")
    if not ledger.exists():
        os.close(os.open(ledger, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    public = key.public_key().public_bytes_raw()
    with closing(sqlite3.connect(ledger)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        ensure_sales(db)
        if db.execute("SELECT 1 FROM sales WHERE issuer != ? LIMIT 1", (public,)).fetchone():
            raise ValueError("Satış kaydı başka bir yayıncıya ait")
        request = (customer, owner, plan, start.isoformat(), paid_eur)
        prior = db.execute("SELECT customer,owner,plan,start,amount,offer,signed FROM sales "
                           "WHERE reference=?", (reference,)).fetchone()
        if prior:
            if prior[:5] != request:
                raise ValueError("İşlem kodu daha önce kullanıldı")
            return prior[5], prior[6]
        license = quote(db, customer, owner, plan, start)
        offer = license.offer
        if expected is not None and expected != license:
            raise ValueError("Teklif değişti. Yeniden kontrol edin.")
        if paid_eur != OFFERS[offer]:
            raise ValueError(f"Beklenen tutar {OFFERS[offer]} EUR")
        payload = license.payload()
        signed = key.sign(payload) + payload
        db.execute("INSERT INTO sales VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (reference, *request, offer, license.end.isoformat(), signed, public))
        return offer, signed


def ensure_sales(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS sales (
        reference TEXT PRIMARY KEY, customer TEXT, owner TEXT, plan TEXT,
        start TEXT, amount INTEGER, offer TEXT, expiry TEXT, signed BLOB, issuer BLOB)""")


def quote(db: sqlite3.Connection, customer: str, owner: str, plan: str, start: date) -> License:
    if plan not in ("pro", "trial", "pilot"):
        raise ValueError("Geçersiz plan")
    expiry = db.execute("SELECT MAX(expiry) FROM sales WHERE customer=? AND plan='pro'",
                        (customer,)).fetchone()[0]
    term_start = start
    if plan in FREE_DAYS:
        if expiry or db.execute("SELECT 1 FROM sales WHERE customer=? AND plan=?",
                                (customer, plan)).fetchone():
            raise ValueError("Bu müşteri için ücretsiz dönem kullanılamaz")
        offer = plan
    elif expiry:
        offer = "renewal"
        term_start = max(start, date.fromisoformat(expiry) + timedelta(days=1))
    else:
        count = db.execute("SELECT COUNT(*) FROM sales WHERE offer='launch'").fetchone()[0]
        offer = "launch" if count < LAUNCH_LIMIT else "annual"
    return License(owner, start, last_day(offer, term_start), offer)
