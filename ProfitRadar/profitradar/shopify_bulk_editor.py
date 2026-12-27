"""Confirm and dispatch one Shopify price mutation per persisted proposal."""
from datetime import UTC, datetime, timedelta
import json
from uuid import uuid4

from .bulk_editor import BulkEditor
from .contracts import ContractError, identifier
from .shopify_prices import ShopifyError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS shopify_price_dispatch (
    tenant TEXT NOT NULL, store TEXT NOT NULL, series TEXT NOT NULL, id TEXT NOT NULL,
    shop TEXT NOT NULL, variant_gid TEXT NOT NULL, actor TEXT NOT NULL, confirmed_at TEXT NOT NULL,
    verified_at TEXT,
    PRIMARY KEY (tenant,store,series,id)
);
CREATE TABLE IF NOT EXISTS shopify_price_undo (
    tenant TEXT NOT NULL, store TEXT NOT NULL, series TEXT NOT NULL,
    original_id TEXT NOT NULL, proposal_id TEXT NOT NULL,
    PRIMARY KEY (tenant,store,series,original_id),
    UNIQUE (tenant,store,series,proposal_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS shopify_pending_variant ON shopify_price_dispatch(shop, variant_gid)
WHERE verified_at IS NULL;
"""


class ShopifyBulkEditor(BulkEditor):
    def __init__(self, database, adapter):
        super().__init__(database)
        self.adapter = adapter
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def _preview_current(self, db, tenant, store, variant, currency):
        current = self.adapter.read(variant, currency)
        return dict(current_price=current["price"], shopify=current)

    @staticmethod
    def _last_dispatch(db, shop, variant_gid):
        return db.execute(
            "SELECT tenant,store,series,id FROM shopify_price_dispatch WHERE shop=? AND variant_gid=? "
            "ORDER BY confirmed_at DESC, rowid DESC LIMIT 1", (shop, variant_gid),
        ).fetchone()

    def price_history(self, actor, tenant, store, series):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            rows = db.execute(
                "SELECT d.*,p.preview,u.original_id FROM shopify_price_dispatch d JOIN price_proposal p "
                "ON (p.tenant,p.store,p.series,p.id)=(d.tenant,d.store,d.series,d.id) "
                "LEFT JOIN shopify_price_undo u ON (u.tenant,u.store,u.series,u.proposal_id)="
                "(d.tenant,d.store,d.series,d.id) WHERE d.tenant=? AND d.store=? AND d.series=? AND d.shop=? "
                "ORDER BY d.confirmed_at DESC,d.rowid DESC", (tenant, store, series, self.adapter.shop),
            )
            history = []
            for row in rows:
                preview = json.loads(row["preview"])
                variant = preview["scenario"]["variant_id"]
                latest = self._last_dispatch(db, row["shop"], row["variant_gid"])
                restorable = (row["verified_at"] and row["original_id"] is None
                              and tuple(latest) == (tenant, store, series, row["id"])
                              and self.adapter.variants.get(variant) == row["variant_gid"])
                history.append(dict(
                    proposal_id=row["id"], variant_id=variant, currency=preview["scenario"]["currency"],
                    old_price=preview["current_price"], new_price=preview["proposed_price"], actor=row["actor"],
                    confirmed_at=row["confirmed_at"], verified_at=row["verified_at"], undo_of=row["original_id"],
                    can_restore=bool(restorable),
                ))
            return history

    def propose_restore(self, actor, tenant, store, series, original_id):
        key = tenant, store, series, identifier(original_id, "original_id")
        scope = key[:3]
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            original = self._journal(db, key)
            row = db.execute("SELECT preview FROM price_proposal WHERE tenant=? AND store=? AND series=? AND id=?",
                             key).fetchone()
            if original is None or row is None or original["shop"] != self.adapter.shop:
                raise LookupError("shopify_price_history_unavailable")
            if not original["verified_at"]:
                raise ContractError("Yalnız doğrulanmış fiyat değişiklikleri geri alınabilir.")
            if db.execute("SELECT 1 FROM shopify_price_undo WHERE tenant=? AND store=? AND series=? AND proposal_id=?",
                          key).fetchone():
                raise ContractError("Bir geri alma işlemi için yeniden geri alma önerisi oluşturulamaz.")
            initial = json.loads(row["preview"])
            variant = initial["scenario"]["variant_id"]
            if self.adapter.variants.get(variant) != original["variant_gid"]:
                raise ContractError("Shopify varyant eşlemesi değişti.")
            existing = db.execute(
                "SELECT p.* FROM shopify_price_undo u JOIN price_proposal p "
                "ON (p.tenant,p.store,p.series,p.id)=(u.tenant,u.store,u.series,u.proposal_id) "
                "WHERE u.tenant=? AND u.store=? AND u.series=? AND u.original_id=?", key,
            ).fetchone()
            now = datetime.now(UTC)
            if existing is not None:
                if existing["created_by"] != actor:
                    raise ContractError("Bu değişiklik için başka bir operatör geri alma önerisi oluşturmuş.")
                if (self._journal(db, (*scope, existing["id"])) or
                        now < datetime.fromisoformat(existing["expires_at"])):
                    return dict(proposal_id=existing["id"], expires_at=existing["expires_at"],
                                **json.loads(existing["preview"]))
            if tuple(self._last_dispatch(db, original["shop"], original["variant_gid"])) != key:
                raise ContractError("Bu varyant için daha yeni bir işlem var.")
            currency = initial["scenario"]["currency"]
            target = dict(initial["shopify"], price=initial["proposed_price"])
            if self.adapter.read(variant, currency) != target:
                raise ContractError("Shopify fiyatı veya varyantı değişti. Geri alma engellendi.")
            revision = self._latest(db, *scope)["revision"]
            preview = dict(undo_of=original_id, scenario=dict(variant_id=variant, currency=currency, revision=revision),
                           shopify=target, current_price=target["price"], proposed_price=initial["current_price"])
            expires = (now + timedelta(minutes=15)).isoformat()
            if existing is None:
                proposal_id = uuid4().hex
                db.execute(
                    "INSERT INTO price_proposal (tenant,store,series,id,preview,created_by,expires_at) VALUES (?,?,?,?,?,?,?)",
                    (*scope, proposal_id, json.dumps(preview), actor, expires),
                )
                db.execute("INSERT INTO shopify_price_undo VALUES (?,?,?,?,?)", (*key, proposal_id))
            else:
                proposal_id = existing["id"]
                db.execute("UPDATE price_proposal SET preview=?,expires_at=? WHERE tenant=? AND store=? AND series=? AND id=?",
                           (json.dumps(preview), expires, *scope, proposal_id))
            return dict(proposal_id=proposal_id, expires_at=expires, **preview)

    def _authorize_batch_dispatch(self, db, scope, batch_id):
        """Only the batch service can dispatch a child price proposal."""
        raise ContractError("Bu toplu işlem bu oturumda çalıştırılamaz.")

    def apply_price(self, actor, tenant, store, series, proposal_id, *, confirmed, proposed_price, _batch_id=None):
        if confirmed is not True:
            raise ContractError("Fiyatı uygulamak için açık onay gerekiyor.")
        key = tenant, store, series, identifier(proposal_id, "proposal_id")
        dispatch = False
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            row = db.execute("SELECT * FROM price_proposal WHERE tenant=? AND store=? AND series=? AND id=?",
                             key).fetchone()
            if row is None or row["created_by"] != actor:
                raise LookupError("price_proposal_unavailable")
            preview = json.loads(row["preview"])
            if preview.get("bulk_id") != _batch_id:
                raise ContractError("Toplu fiyat satırı yalnızca toplu onayla uygulanabilir.")
            if proposed_price != preview["proposed_price"] or "shopify" not in preview:
                raise ContractError("Onaylanan Shopify fiyatı öneriyle eşleşmiyor.")
            target = preview["shopify"]
            scenario = preview["scenario"]
            variant, currency = scenario["variant_id"], scenario["currency"]
            if target["shop"] != self.adapter.shop or target["variant_gid"] != self.adapter.variants.get(variant):
                raise ContractError("Shopify mağazası veya varyant eşlemesi değişti.")
            journal = self._journal(db, key)
            if journal is not None and journal["verified_at"]:
                return self._result(proposal_id, proposed_price, journal)
            if journal is None:
                if _batch_id is not None:
                    self._authorize_batch_dispatch(db, (tenant, store, series), _batch_id)
                now = datetime.now(UTC)
                if now >= datetime.fromisoformat(row["expires_at"]):
                    raise ContractError("Önerinin süresi doldu. Yeni önizleme oluşturun.")
                if self._latest(db, tenant, store, series)["revision"] != scenario["revision"]:
                    raise ContractError("Rapor revizyonu değişti. Yeni önizleme oluşturun.")
                if db.execute("SELECT 1 FROM shopify_price_dispatch WHERE shop=? AND variant_gid=? "
                              "AND verified_at IS NULL", (target["shop"], target["variant_gid"])).fetchone():
                    raise ContractError("Bu varyantın önceki Shopify işlemi henüz doğrulanmadı.")
                if "undo_of" in preview:
                    latest = self._last_dispatch(db, target["shop"], target["variant_gid"])
                    if latest is None or tuple(latest) != (tenant, store, series, preview["undo_of"]):
                        raise ContractError("Bu varyant için daha yeni bir işlem var.")
                if self.adapter.read(variant, currency) != target:
                    raise ContractError("Shopify fiyatı veya varyantı değişti. Yeni önizleme oluşturun.")
                db.execute("INSERT INTO shopify_price_dispatch VALUES (?,?,?,?,?,?,?,?,NULL)",
                           (*key, target["shop"], target["variant_gid"], actor, now.isoformat()))
                dispatch = True

        # The intent is committed before any network write. Replays only read Shopify.
        if dispatch:
            try:
                self.adapter.write(target, currency, proposed_price)
            except ShopifyError:
                pass
        try:
            verified = self.adapter.read(variant, currency) == dict(target, price=proposed_price)
        except ShopifyError:
            verified = False
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            if verified:
                db.execute("UPDATE shopify_price_dispatch SET verified_at=? WHERE tenant=? AND store=? "
                           "AND series=? AND id=? AND verified_at IS NULL", (datetime.now(UTC).isoformat(), *key))
            return self._result(proposal_id, proposed_price, self._journal(db, key))

    @staticmethod
    def _journal(db, key):
        return db.execute("SELECT * FROM shopify_price_dispatch WHERE tenant=? AND store=? AND series=? AND id=?",
                          key).fetchone()

    @staticmethod
    def _result(proposal_id, price, row):
        return dict(proposal_id=proposal_id, price=price,
                    state="verified" if row["verified_at"] else "pending",
                    shop=row["shop"], verified_at=row["verified_at"])
