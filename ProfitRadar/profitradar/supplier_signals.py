"""Tenant-scoped SupplierGuard proposals with explicit variant and cost approval."""
import json
from datetime import UTC, datetime

from .contracts import ContractError, currency_of, day, identifier, money, required
from .tenant_pilot import TenantPilot

_SCHEMA = """
CREATE TABLE IF NOT EXISTS supplier_mapping (
    tenant TEXT NOT NULL, store TEXT NOT NULL, supplier TEXT NOT NULL,
    sku TEXT NOT NULL, variant TEXT NOT NULL,
    PRIMARY KEY (tenant, store, supplier, sku, variant)
);
CREATE TABLE IF NOT EXISTS supplier_signal (
    tenant TEXT NOT NULL, store TEXT NOT NULL, event_id TEXT NOT NULL,
    payload TEXT NOT NULL, variant TEXT NOT NULL,
    approved_by TEXT, approved_at TEXT, valid_from TEXT,
    PRIMARY KEY (tenant, store, event_id)
);
"""


class SupplierSignals(TenantPilot):
    """Use the pilot membership store and an authenticated host actor."""

    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def map_variant(self, actor, tenant, store, supplier, sku, variant):
        """Register an exact candidate supplied by the operator."""
        key = tuple(identifier(value, field) for field, value in
                    zip(("supplier_id", "supplier_sku", "variant_id"), (supplier, sku, variant)))
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            db.execute("INSERT OR IGNORE INTO supplier_mapping VALUES (?, ?, ?, ?, ?)",
                       (tenant, store, *key))

    def unmap_variant(self, actor, tenant, store, supplier, sku, variant):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            db.execute(
                "DELETE FROM supplier_mapping WHERE tenant=? AND store=? AND supplier=? AND sku=? AND variant=?",
                (tenant, store, supplier, sku, variant),
            )

    @staticmethod
    def _candidates(db, tenant, store, supplier, sku):
        return [row["variant"] for row in db.execute(
            "SELECT variant FROM supplier_mapping WHERE tenant=? AND store=? AND supplier=? AND sku=? ORDER BY variant",
            (tenant, store, supplier, sku),
        )]

    @classmethod
    def _resolve(cls, db, tenant, store, supplier, sku):
        candidates = cls._candidates(db, tenant, store, supplier, sku)
        if len(candidates) != 1:
            raise ContractError("ambiguous_mapping" if candidates else "missing_mapping")
        return candidates[0]

    @staticmethod
    def _read(db, tenant, store, event_id):
        row = db.execute(
            "SELECT * FROM supplier_signal WHERE tenant=? AND store=? AND event_id=?",
            (tenant, store, event_id),
        ).fetchone()
        if row is None:
            raise LookupError("signal_unavailable")
        return row

    @staticmethod
    def _view(row):
        payload = json.loads(row["payload"])
        currency = payload["currency"]
        delta = money(payload["new_cost"], currency, "new_cost") - money(
            payload["previous_cost"], currency, "previous_cost")
        return {
            **payload, "variant_id": row["variant"],
            "status": "approved" if row["approved_by"] else "pending",
            "estimated_unit_contribution_change": {"currency": currency, "minor_units": str(-delta)},
            "approved_by": row["approved_by"], "approved_at": row["approved_at"],
            "valid_from": row["valid_from"],
        }

    def receive(self, actor, tenant, store, signal):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            result, _ = self._receive(db, tenant, store, signal)
            return result

    def _receive(self, db, tenant, store, signal, *, expected_variant=None):
        fields = ("schema_version event_id supplier_id supplier_sku observed_on source_ref "
                  "currency previous_cost new_cost")
        signal = required(signal, fields, "signal")
        if set(signal) != set(fields.split()):
            raise ContractError("unknown_signal_field")
        if type(signal["schema_version"]) is not int or signal["schema_version"] != 1:
            raise ContractError("unsupported_signal_version")
        for key in ("event_id", "supplier_id", "supplier_sku", "source_ref"):
            identifier(signal[key], key)
        day(signal["observed_on"], "observed_on")
        currency = currency_of(signal, "signal")
        for key in ("previous_cost", "new_cost"):
            value = signal[key]
            money(value, currency, key)
            if set(value) != {"currency", "minor_units"}:
                raise ContractError("unknown_money_field")
        if signal["previous_cost"] == signal["new_cost"]:
            raise ContractError("unchanged_cost")
        payload = json.dumps(signal, sort_keys=True)
        scope = tenant, store, signal["event_id"]
        existing = db.execute(
            "SELECT * FROM supplier_signal WHERE tenant=? AND store=? AND event_id=?", scope,
        ).fetchone()
        if existing is not None:
            if existing["payload"] != payload or (expected_variant is not None and
                                                  expected_variant != existing["variant"]):
                raise ContractError("conflicting_signal")
            return self._view(existing), False
        variant = self._resolve(db, tenant, store, signal["supplier_id"], signal["supplier_sku"])
        if expected_variant is not None and variant != expected_variant:
            raise ContractError("variant_mapping_mismatch")
        db.execute("INSERT INTO supplier_signal (tenant,store,event_id,payload,variant) VALUES (?,?,?,?,?)",
                   (*scope, payload, variant))
        return self._view(self._read(db, *scope)), True


    def approve(self, actor, tenant, store, event_id, *, variant_id, new_cost, valid_from):
        """Confirm the exact variant, price and effective day presented to the actor."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            return self._approve(db, actor, tenant, store, event_id, variant_id, new_cost, valid_from)

    def _approve(self, db, actor, tenant, store, event_id, variant_id, new_cost, valid_from):
        effective = day(valid_from, "valid_from")
        now = datetime.now(UTC)
        scope = tenant, store, event_id
        row = self._read(db, *scope)
        signal = json.loads(row["payload"])
        if variant_id != row["variant"] or new_cost != signal["new_cost"]:
            raise ContractError("approval_mismatch")
        if row["approved_by"] is not None:
            if row["valid_from"] != valid_from:
                raise ContractError("approval_conflict")
            return self._view(row)
        if effective < max(now.date(), day(signal["observed_on"], "observed_on")):
            raise ContractError("retroactive_approval")
        if self._resolve(db, tenant, store, signal["supplier_id"], signal["supplier_sku"]) != variant_id:
            raise ContractError("approval_mapping_changed")
        db.execute(
            "UPDATE supplier_signal SET approved_by=?, approved_at=?, valid_from=? "
            "WHERE tenant=? AND store=? AND event_id=?",
            (actor, now.isoformat(), valid_from, *scope),
        )
        return self._view(self._read(db, *scope))


    def approved_cost(self, actor, tenant, store, event_id):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            return self._approved_cost(db, tenant, store, event_id)

    def _approved_cost(self, db, tenant, store, event_id):
        row = self._read(db, tenant, store, event_id)
        if row["approved_by"] is None:
            raise ContractError("cost_not_approved")
        signal = json.loads(row["payload"])
        return {
            "variant_id": row["variant"], "currency": signal["currency"],
            "unit_cost": signal["new_cost"], "valid_from": row["valid_from"],
            "valid_to": None, "source_ref": signal["source_ref"], "approval_ref": event_id,
        }
