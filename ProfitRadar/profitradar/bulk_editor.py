"""Explicit approval and atomic application to the local pilot price catalog."""
import argparse
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .contracts import ContractError, currency_of, identifier, money, required
from .finance_revisions import FinanceRevisions
from .margin_simulator import simulate
from .price_spy import compare_prices
from .reader import PRECISION, parse_amount

_SCHEMA = """
CREATE TABLE IF NOT EXISTS price_editor (
    tenant TEXT NOT NULL, store TEXT NOT NULL, actor TEXT NOT NULL,
    PRIMARY KEY (tenant,store,actor)
);
CREATE TABLE IF NOT EXISTS local_catalog_price (
    tenant TEXT NOT NULL, store TEXT NOT NULL, variant TEXT NOT NULL, currency TEXT NOT NULL,
    price TEXT NOT NULL, version INTEGER NOT NULL,
    PRIMARY KEY (tenant,store,variant,currency)
);
CREATE TABLE IF NOT EXISTS price_proposal (
    tenant TEXT NOT NULL, store TEXT NOT NULL, series TEXT NOT NULL, id TEXT NOT NULL,
    preview TEXT NOT NULL, created_by TEXT NOT NULL, expires_at TEXT NOT NULL,
    applied_by TEXT, applied_at TEXT, applied_version INTEGER,
    PRIMARY KEY (tenant,store,series,id)
);
"""


class BulkEditor(FinanceRevisions):
    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def grant_price_editor(self, actor, tenant, store):
        """Trusted operator command. Requires an existing store membership."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            db.execute("INSERT OR IGNORE INTO price_editor VALUES (?,?,?)", (tenant, store, actor))

    def _authorize_price(self, db, actor, tenant, store):
        self._authorize(db, actor, tenant, store)
        if not db.execute("SELECT 1 FROM price_editor WHERE tenant=? AND store=? AND actor=?",
                          (tenant, store, actor)).fetchone():
            raise PermissionError("price_edit_denied")

    def seed_price(self, actor, tenant, store, variant, currency, price):
        """Load the operator's current SKU price into the local catalog."""
        identifier(variant, "variant")
        currency_of({"currency": currency}, "price")
        units = money(dict(currency=currency, minor_units=price), currency, "price")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            db.execute(
                "INSERT INTO local_catalog_price VALUES (?,?,?,?,?,1) "
                "ON CONFLICT(tenant,store,variant,currency) DO UPDATE SET "
                "price=excluded.price,version=version+1 WHERE price<>excluded.price",
                (tenant, store, variant, currency, str(units)),
            )

    @staticmethod
    def _catalog_price(db, tenant, store, variant, currency):
        row = db.execute("SELECT price,version FROM local_catalog_price "
                         "WHERE tenant=? AND store=? AND variant=? AND currency=?",
                         (tenant, store, variant, currency)).fetchone()
        if row is None:
            raise ContractError("Bu SKU ve para birimi için yerel katalog fiyatı yok.")
        return row

    @staticmethod
    def _latest(db, tenant, store, series):
        row = db.execute(
            "SELECT * FROM finance_revision WHERE tenant=? AND store=? AND series=? "
            "ORDER BY revision DESC LIMIT 1", (tenant, store, series),
        ).fetchone()
        if row is None:
            raise LookupError("finance_series_unavailable")
        return row

    def _preview_current(self, db, tenant, store, variant, currency):
        current = self._catalog_price(db, tenant, store, variant, currency)
        return dict(current_price=current["price"], expected_version=current["version"])

    def propose_price(self, actor, tenant, store, series, inputs):
        data = required(inputs, "revision", "scenario")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            return self._propose_price(db, actor, tenant, store, series, data)

    def _propose_price(self, db, actor, tenant, store, series, data, **metadata):
        scope = tenant, store, series
        revision = self._latest(db, *scope)
        if type(data["revision"]) is not int or data["revision"] != revision["revision"]:
            raise ContractError("Fiyat önerisi için en güncel rapor revizyonunu seçin.")
        scenario = simulate(self._snapshot(revision), data)
        variant, currency = scenario["variant_id"], scenario["currency"]
        current = self._preview_current(db, tenant, store, variant, currency)
        proposed = scenario["target"]["price"]
        if proposed == current["current_price"]:
            raise ContractError("Hedef fiyat yerel katalogda zaten uygulanmış.")
        prices = compare_prices(self.database, actor, tenant, store, scenario, data["effective_on"])
        preview = dict(scenario=scenario, competitors=prices, **current, proposed_price=proposed,
                       effective_on=data["effective_on"], inputs=data)
        preview.update(metadata)
        proposal_id = uuid4().hex
        expires = (datetime.now(UTC) + timedelta(minutes=15)).isoformat()
        db.execute(
            "INSERT INTO price_proposal (tenant,store,series,id,preview,created_by,expires_at) VALUES (?,?,?,?,?,?,?)",
            (*scope, proposal_id, json.dumps(preview), actor, expires),
        )
        return dict(proposal_id=proposal_id, expires_at=expires, **preview)

    def apply_price(self, actor, tenant, store, series, proposal_id, *, confirmed, proposed_price):
        if confirmed is not True:
            raise ContractError("Fiyatı uygulamak için açık onay gerekiyor.")
        key = tenant, store, series, identifier(proposal_id, "proposal_id")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            row = db.execute("SELECT * FROM price_proposal WHERE tenant=? AND store=? AND series=? AND id=?",
                             key).fetchone()
            if row is None or row["created_by"] != actor:
                raise LookupError("price_proposal_unavailable")
            preview = json.loads(row["preview"])
            if "shopify" in preview:
                raise ContractError("Bu öneri Shopify test mağazası oturumunda uygulanabilir.")
            if proposed_price != preview["proposed_price"]:
                raise ContractError("Onaylanan fiyat öneriyle eşleşmiyor.")
            if row["applied_at"] is not None:
                return self._applied(row, preview)
            now = datetime.now(UTC)
            if now >= datetime.fromisoformat(row["expires_at"]):
                raise ContractError("Önerinin süresi doldu. Yeni önizleme oluşturun.")
            scenario = preview["scenario"]
            if self._latest(db, tenant, store, series)["revision"] != scenario["revision"]:
                raise ContractError("Rapor revizyonu değişti. Yeni önizleme oluşturun.")
            variant, currency = scenario["variant_id"], scenario["currency"]
            applied = db.execute(
                "UPDATE local_catalog_price SET price=?,version=version+1 "
                "WHERE tenant=? AND store=? AND variant=? AND currency=? AND price=? AND version=?",
                (proposed_price, tenant, store, variant, currency,
                 preview["current_price"], preview["expected_version"]),
            )
            if applied.rowcount != 1:
                raise ContractError("Yerel katalog fiyatı değişti. Yeni önizleme oluşturun.")
            db.execute("UPDATE price_proposal SET applied_by=?,applied_at=?,applied_version=? "
                       "WHERE tenant=? AND store=? AND series=? AND id=?",
                       (actor, now.isoformat(), preview["expected_version"] + 1, *key))
            saved = db.execute("SELECT * FROM price_proposal WHERE tenant=? AND store=? AND series=? AND id=?",
                               key).fetchone()
            return self._applied(saved, preview)

    @staticmethod
    def _applied(row, preview):
        return dict(proposal_id=row["id"], price=preview["proposed_price"], version=row["applied_version"],
                    actor=row["applied_by"], applied_at=row["applied_at"])


def main(argv=None):
    parser = argparse.ArgumentParser(description="BulkEditor yerel fiyat kataloğu ve yetkileri.")
    parser.add_argument("database", type=Path)
    for name in ("actor", "tenant", "store"):
        parser.add_argument(name)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("grant")
    seed = commands.add_parser("seed")
    for name in ("variant", "currency", "price"):
        seed.add_argument(name)
    args = parser.parse_args(argv)
    try:
        service = BulkEditor(args.database)
        scope = args.actor, args.tenant, args.store
        if args.command == "grant":
            service.grant_price_editor(*scope)
        else:
            code = currency_of({"currency": args.currency}, "price")
            service.seed_price(*scope, args.variant, code, str(parse_amount(args.price, PRECISION[code], "price")))
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
