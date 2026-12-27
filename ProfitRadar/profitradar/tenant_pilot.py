"""Local service for tenant-scoped CSV snapshots."""
import hashlib
import io
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .engine import summarize
from .i18n import InputError
from .inputs import MAX_BYTES
from .reader import read_orders

_SCHEMA = """
CREATE TABLE IF NOT EXISTS membership (
    tenant TEXT NOT NULL, store TEXT NOT NULL, actor TEXT NOT NULL,
    PRIMARY KEY (tenant, store, actor)
);
CREATE TABLE IF NOT EXISTS import_job (
    id INTEGER PRIMARY KEY, tenant TEXT NOT NULL, store TEXT NOT NULL,
    digest TEXT NOT NULL, content BLOB NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','failed','succeeded')),
    error TEXT, report TEXT,
    UNIQUE (tenant, store, digest)
);
CREATE INDEX IF NOT EXISTS store_reports ON import_job (tenant, store, state, id);
"""


class TenantPilot:
    """Call with an authenticated actor supplied by the host, never the request body."""

    def __init__(self, database: Path):
        self.database = database
        with self._connect() as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.database, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def grant(self, actor: str, tenant: str, store: str) -> None:
        """Provision membership through the trusted operator interface."""
        if any(not isinstance(value, str) or not value.strip() for value in (actor, tenant, store)):
            raise ValueError("invalid membership")
        with self._connect() as db:
            db.execute("INSERT OR IGNORE INTO membership VALUES (?, ?, ?)", (tenant, store, actor))

    @staticmethod
    def _authorize(db, actor, tenant, store):
        if db.execute("SELECT 1 FROM membership WHERE tenant=? AND store=? AND actor=?",
                      (tenant, store, actor)).fetchone() is None:
            raise PermissionError("store access denied")

    def submit(self, actor: str, tenant: str, store: str, content: bytes) -> int:
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            if not isinstance(content, bytes) or not 0 < len(content) <= MAX_BYTES:
                raise ValueError("invalid CSV size or type")
            digest = hashlib.sha256(content).hexdigest()
            db.execute(
                "INSERT INTO import_job (tenant,store,digest,content) VALUES (?,?,?,?) "
                "ON CONFLICT(tenant,store,digest) DO NOTHING",
                (tenant, store, digest, content),
            )
            return db.execute(
                "SELECT id FROM import_job WHERE tenant=? AND store=? AND digest=?",
                (tenant, store, digest),
            ).fetchone()["id"]

    @staticmethod
    def _lookup(db, tenant, store, job_id):
        row = db.execute("SELECT * FROM import_job WHERE tenant=? AND store=? AND id=?",
                         (tenant, store, job_id)).fetchone()
        if row is None:
            raise LookupError("import job unavailable")
        return row

    def job(self, actor: str, tenant: str, store: str, job_id: int) -> dict:
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            row = self._lookup(db, tenant, store, job_id)
            return {key: row[key] for key in ("id", "state", "error")}

    def file(self, actor: str, tenant: str, store: str, job_id: int) -> bytes:
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            return self._lookup(db, tenant, store, job_id)["content"]

    def run(self, actor: str, tenant: str, store: str, job_id: int) -> str:
        """Process a queued job. Re-execution safely converges on one terminal state."""
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            row = self._lookup(db, tenant, store, job_id)
        if row["state"] != "pending":
            return row["state"]

        try:
            with io.TextIOWrapper(io.BytesIO(row["content"]), encoding="utf-8-sig", newline="") as stream:
                reports = summarize(read_orders(stream))
            report = json.dumps([
                dict(currency=r.currency, count=r.count, net_sales=str(r.net_sales),
                     expenses=str(r.expenses), contribution=str(r.contribution))
                for r in reports
            ])
            state, error = "succeeded", None
        except InputError as exc:
            state, error, report = "failed", exc.key, None

        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            db.execute(
                "UPDATE import_job SET state=?, error=?, report=? "
                "WHERE tenant=? AND store=? AND id=? AND state='pending'",
                (state, error, report, tenant, store, job_id),
            )
            return self._lookup(db, tenant, store, job_id)["state"]

    def report(self, actor: str, tenant: str, store: str) -> dict | None:
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            row = db.execute(
                "SELECT id, report FROM import_job WHERE tenant=? AND store=? AND state='succeeded' "
                "ORDER BY id DESC LIMIT 1",
                (tenant, store),
            ).fetchone()
        if row is None:
            return None
        return {"job_id": row["id"], "totals": json.loads(row["report"])}
