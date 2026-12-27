"""Persistent, tenant-scoped snapshots of finance batches and their reports."""
import json
from dataclasses import asdict
from uuid import uuid4

from . import DISPLAY_VERSION
from .adprofit import campaign_snapshot
from .contracts import ContractError, calculate_batch, identifier, required
from .supplier_catalog import _recalculate
from .supplier_signals import SupplierSignals

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cost_approver (
    tenant TEXT NOT NULL, store TEXT NOT NULL, actor TEXT NOT NULL,
    PRIMARY KEY (tenant, store, actor)
);
CREATE TABLE IF NOT EXISTS finance_revision (
    tenant TEXT NOT NULL, store TEXT NOT NULL, series TEXT NOT NULL,
    revision INTEGER NOT NULL, approval TEXT, payload TEXT NOT NULL,
    reports TEXT NOT NULL, engine_version TEXT NOT NULL,
    PRIMARY KEY (tenant, store, series, revision),
    UNIQUE (tenant, store, series, approval)
);
"""


class FinanceRevisions(SupplierSignals):
    """A series starts with one immutable finance batch and advances by approval."""

    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    @staticmethod
    def _snapshot(row):
        stored = json.loads(row["reports"])
        result = dict(revision=row["revision"], approval=row["approval"],
                      batch=json.loads(row["payload"]), engine_version=row["engine_version"])
        if isinstance(stored, list):
            return dict(result, reports=stored)
        return dict(result, reports=stored["totals"], campaigns=stored["campaigns"])

    def _insert(self, db, scope, revision, approval, batch, reports):
        totals = [asdict(report) for report in reports]
        stored = dict(totals=totals, campaigns=campaign_snapshot(batch)) if "campaign_assignments" in batch else totals
        values = (*scope, revision, approval, json.dumps(batch, sort_keys=True, allow_nan=False),
                  json.dumps(stored), DISPLAY_VERSION)
        db.execute("INSERT INTO finance_revision VALUES (?, ?, ?, ?, ?, ?, ?, ?)", values)
        return self._snapshot(self._find(db, scope, revision))

    @staticmethod
    def _find(db, scope, revision):
        row = db.execute(
            "SELECT * FROM finance_revision WHERE tenant=? AND store=? AND series=? AND revision=?",
            (*scope, revision),
        ).fetchone()
        if row is None:
            raise LookupError("finance_revision_unavailable")
        return row

    def start_series(self, actor, tenant, store, batch):
        batch = required(batch, "tenant_id store_id batch_id cost_versions", "batch")
        if (batch["tenant_id"], batch["store_id"]) != (tenant, store):
            raise PermissionError("batch_scope_mismatch")
        series = identifier(batch["batch_id"], "batch_id")
        scope = tenant, store, series
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            reports = calculate_batch(batch)
            if any("approval_ref" in version for version in batch["cost_versions"]):
                raise ContractError("initial_batch_has_approval")
            try:
                initial = self._find(db, scope, 1)
            except LookupError:
                return self._insert(db, scope, 1, None, batch, reports)
            if initial["payload"] != json.dumps(batch, sort_keys=True, allow_nan=False):
                raise ContractError("finance_series_conflict")
            return self._snapshot(initial)

    def apply_approval(self, actor, tenant, store, series, event_id):
        scope = tenant, store, series
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            return self._apply_approval(db, tenant, store, series, event_id)

    def _apply_approval(self, db, tenant, store, series, event_id):
        scope = tenant, store, series
        prior = db.execute(
            "SELECT * FROM finance_revision WHERE tenant=? AND store=? AND series=? AND approval=?",
            (*scope, event_id),
        ).fetchone()
        if prior is not None:
            return self._snapshot(prior)
        latest = db.execute(
            "SELECT * FROM finance_revision WHERE tenant=? AND store=? AND series=? "
            "ORDER BY revision DESC LIMIT 1", scope,
        ).fetchone()
        if latest is None:
            raise LookupError("finance_series_unavailable")
        approval = self._approved_cost(db, tenant, store, event_id)
        revised, reports = _recalculate(json.loads(latest["payload"]), event_id, approval, uuid4().hex)
        return self._insert(db, scope, latest["revision"] + 1, event_id, revised, reports)


    def grant_cost_approval(self, actor, tenant, store):
        """Provision approval authority from the trusted local operator interface."""
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            db.execute("INSERT OR IGNORE INTO cost_approver VALUES (?, ?, ?)", (tenant, store, actor))

    def _authorize_cost(self, db, actor, tenant, store):
        self._authorize(db, actor, tenant, store)
        if db.execute("SELECT 1 FROM cost_approver WHERE tenant=? AND store=? AND actor=?",
                      (tenant, store, actor)).fetchone() is None:
            raise PermissionError("cost_approval_denied")

    def sku_mappings(self, actor, tenant, store):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            rows = db.execute(
                "SELECT supplier, sku, variant FROM supplier_mapping WHERE tenant=? AND store=? "
                "ORDER BY supplier, sku, variant", (tenant, store),
            )
            groups = {}
            for row in rows:
                groups.setdefault((row["supplier"], row["sku"]), []).append(row["variant"])
            return [dict(supplier_id=supplier, supplier_sku=sku, candidates=candidates)
                    for (supplier, sku), candidates in groups.items()]

    def replace_sku_mapping(self, actor, tenant, store, supplier, sku, *, expected, variant):
        supplier = identifier(supplier, "supplier_id")
        sku = identifier(sku, "supplier_sku")
        if not isinstance(expected, list):
            raise ContractError("invalid_mapping_candidates")
        before = sorted(identifier(value, "candidate") for value in expected)
        if variant is not None:
            variant = identifier(variant, "variant_id")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_cost(db, actor, tenant, store)
            key = tenant, store, supplier, sku
            if self._candidates(db, *key) != before:
                raise ContractError("stale_mapping")
            db.execute("DELETE FROM supplier_mapping WHERE tenant=? AND store=? AND supplier=? AND sku=?", key)
            if variant is not None:
                db.execute("INSERT INTO supplier_mapping VALUES (?, ?, ?, ?, ?)", (*key, variant))

    def offers(self, actor, tenant, store, series):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            return [self._view(row) for row in db.execute(
                "SELECT s.* FROM supplier_signal s WHERE s.tenant=? AND s.store=? "
                "AND NOT EXISTS (SELECT 1 FROM finance_revision r WHERE r.tenant=s.tenant "
                "AND r.store=s.store AND r.series=? AND r.approval=s.event_id) ORDER BY s.event_id",
                (tenant, store, series),
            )]

    def approve_and_apply(self, actor, tenant, store, series, event_id, *, variant_id, new_cost, valid_from):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_cost(db, actor, tenant, store)
            self._approve(db, actor, tenant, store, event_id, variant_id, new_cost, valid_from)
            return self._apply_approval(db, tenant, store, series, event_id)

    def read_revision(self, actor, tenant, store, series, revision):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            return self._snapshot(self._find(db, (tenant, store, series), revision))

    def list_revisions(self, actor, tenant, store, series):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            return [row["revision"] for row in db.execute(
                "SELECT revision FROM finance_revision WHERE tenant=? AND store=? AND series=? "
                "ORDER BY revision", (tenant, store, series),
            )]
