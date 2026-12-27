"""A single explicit approval for an ordered list of Shopify price proposals."""
from datetime import UTC, datetime
import json
from uuid import uuid4

from .contracts import ContractError, identifier, required
from .shopify_bulk_editor import ShopifyBulkEditor

MAX_ITEMS = 10
_SCHEMA = """
CREATE TABLE IF NOT EXISTS shopify_price_batch (
    tenant TEXT NOT NULL, store TEXT NOT NULL, series TEXT NOT NULL, id TEXT NOT NULL,
    actor TEXT NOT NULL, previews TEXT NOT NULL, state TEXT NOT NULL,
    results TEXT NOT NULL, confirmed_at TEXT,
    PRIMARY KEY (tenant,store,series,id)
);
CREATE TABLE IF NOT EXISTS shopify_batch_continuation (
    tenant TEXT NOT NULL, store TEXT NOT NULL, series TEXT NOT NULL,
    parent TEXT NOT NULL, child TEXT NOT NULL,
    PRIMARY KEY (tenant,store,series,parent),
    UNIQUE (tenant,store,series,child)
);
"""


class ShopifyPriceBatch(ShopifyBulkEditor):
    def __init__(self, database, adapter):
        super().__init__(database, adapter)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def propose_batch(self, actor, tenant, store, series, scenarios):
        if not isinstance(scenarios, list) or not 2 <= len(scenarios) <= MAX_ITEMS:
            raise ContractError("Toplu öneriye 2–10 farklı Shopify varyantı ekleyin.")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            return self._new_batch(db, actor, (tenant, store, series), scenarios)

    def _new_batch(self, db, actor, scope, scenarios, *, original_targets=None):
        batch_id = uuid4().hex
        previews = [self._propose_price(db, actor, *scope, required(item, "revision", "scenario"),
                                       bulk_id=batch_id) for item in scenarios]
        targets = [row["shopify"]["variant_gid"] for row in previews]
        if len(set(targets)) != len(targets):
            raise ContractError("Aynı Shopify varyantı toplu öneride bir kez yer alabilir.")
        if original_targets is not None:
            current_targets = [(row["shopify"]["shop"], row["shopify"]["variant_gid"],
                                row["shopify"]["product_gid"]) for row in previews]
            if current_targets != original_targets:
                raise ContractError("Shopify mağazası veya varyant eşlemesi değişti.")
        db.execute("INSERT INTO shopify_price_batch VALUES (?,?,?,?,?,?,'draft','[]',NULL)",
                   (*scope, batch_id, actor, json.dumps(previews)))
        return dict(batch_id=batch_id, items=previews)

    def _authorize_batch_dispatch(self, db, scope, batch_id):
        if self._batch(db, (*scope, batch_id))["state"] != "running":
            raise ContractError("Toplu işlem durduruldu. Bu SKU gönderilmedi.")

    def _unsent(self, db, scope, row):
        previews = json.loads(row["previews"])
        results = json.loads(row["results"])
        return [item for item, result in zip(previews, results, strict=True)
                if result["state"] in ("not_attempted", "rejected")
                and self._journal(db, (*scope, item["proposal_id"])) is None]

    def batch_history(self, actor, tenant, store, series):
        scope = tenant, store, series
        with self._connect() as db:
            db.execute("BEGIN")
            self._authorize_price(db, actor, tenant, store)
            batches = []
            rows = db.execute(
                "SELECT b.*, c.parent FROM shopify_price_batch b LEFT JOIN shopify_batch_continuation c "
                "ON (b.tenant,b.store,b.series,b.id)=(c.tenant,c.store,c.series,c.child) "
                "WHERE b.tenant=? AND b.store=? AND b.series=? AND b.actor=? "
                "AND b.confirmed_at IS NOT NULL ORDER BY b.confirmed_at DESC,b.id DESC LIMIT 20",
                (*scope, actor),
            )
            for row in rows:
                batch = self._result_batch(row)
                batch.update(confirmed_at=row["confirmed_at"], parent_batch_id=row["parent"])
                for result, item in zip(batch["items"], json.loads(row["previews"]), strict=True):
                    journal = self._journal(db, (*scope, item["proposal_id"]))
                    if journal is not None:
                        result["state"] = "verified" if journal["verified_at"] else "pending"
                    result.update(current_price=item["current_price"], proposed_price=item["proposed_price"],
                                  currency=item["scenario"]["currency"])
                batches.append(batch)
            return batches

    def recoverable_batches(self, actor, tenant, store, series):
        scope = tenant, store, series
        with self._connect() as db:
            self._authorize_price(db, actor, tenant, store)
            result = []
            rows = db.execute(
                "SELECT b.*, c.child FROM shopify_price_batch b LEFT JOIN shopify_batch_continuation c "
                "ON (b.tenant,b.store,b.series,b.id)=(c.tenant,c.store,c.series,c.parent) "
                "WHERE b.tenant=? AND b.store=? AND b.series=? AND b.actor=? "
                "AND b.state IN ('rejected','stopped','running') ORDER BY b.confirmed_at DESC LIMIT 20",
                (*scope, actor),
            )
            for row in rows:
                pending = self._unsent(db, scope, row)
                child = self._batch(db, (*scope, row["child"])) if row["child"] else None
                if child is not None and child["state"] != "draft":
                    continue
                if pending:
                    result.append(dict(batch_id=row["id"], state=row["state"], confirmed_at=row["confirmed_at"],
                                       pending=[item["scenario"]["variant_id"] for item in pending]))
            return result

    def preview_remaining(self, actor, tenant, store, series, batch_id):
        scope = tenant, store, series
        key = (*scope, identifier(batch_id, "batch_id"))
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            parent = self._batch(db, key)
            if parent["actor"] != actor:
                raise LookupError("shopify_price_batch_unavailable")
            if parent["state"] not in ("rejected", "stopped", "running"):
                raise ContractError("Bu toplu işlemde devam edilecek gönderilmemiş satır yok.")
            link = db.execute(
                "SELECT child FROM shopify_batch_continuation WHERE tenant=? AND store=? AND series=? AND parent=?",
                key,
            ).fetchone()
            if link:
                child = self._batch(db, (*scope, link["child"]))
                if child["state"] != "draft":
                    raise ContractError("Bu işlemden zaten devam edildi. Son denemenin sonuçlarını açın.")
                previews = json.loads(child["previews"])
                revision = self._latest(db, *scope)["revision"]
                now = datetime.now(UTC)
                if all(datetime.fromisoformat(item["expires_at"]) > now and item["scenario"]["revision"] == revision
                       for item in previews):
                    return dict(batch_id=child["id"], items=previews)
                db.execute("UPDATE shopify_price_batch SET state='superseded' WHERE tenant=? AND store=? "
                           "AND series=? AND id=?", (*scope, child["id"]))
            unsent = self._unsent(db, scope, parent)
            if not unsent:
                raise ContractError("Gönderilmediği doğrulanmış SKU yok.")
            # Fence the original worker in the same transaction as the new preview.
            db.execute("UPDATE shopify_price_batch SET state='stopped' WHERE tenant=? AND store=? "
                       "AND series=? AND id=? AND state='running'", key)
            revision = self._latest(db, *scope)["revision"]
            targets = [(item["shopify"]["shop"], item["shopify"]["variant_gid"],
                        item["shopify"]["product_gid"]) for item in unsent]
            result = self._new_batch(db, actor, scope, [item["inputs"] | {"revision": revision} for item in unsent],
                                     original_targets=targets)
            db.execute("INSERT INTO shopify_batch_continuation VALUES (?,?,?,?,?) "
                       "ON CONFLICT(tenant,store,series,parent) DO UPDATE SET child=excluded.child",
                       (*key, result["batch_id"]))
            return result

    @staticmethod
    def _batch(db, scope):
        result = db.execute("SELECT * FROM shopify_price_batch WHERE tenant=? AND store=? AND series=? AND id=?",
                            scope).fetchone()
        if result is None:
            raise LookupError("shopify_price_batch_unavailable")
        return result

    @staticmethod
    def _result_batch(row):
        return dict(batch_id=row["id"], state=row["state"], items=json.loads(row["results"]))

    def apply_batch(self, actor, tenant, store, series, batch_id, *, confirmed):
        if confirmed is not True:
            raise ContractError("Toplu fiyat güncellemesi için açık onay gerekiyor.")
        scope = tenant, store, series, identifier(batch_id, "batch_id")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_price(db, actor, tenant, store)
            row = self._batch(db, scope)
            if row["actor"] != actor:
                raise LookupError("shopify_price_batch_unavailable")
            if row["state"] != "draft":
                return self._result_batch(row)
            previews = json.loads(row["previews"])
            results = [dict(variant_id=item["scenario"]["variant_id"], state="not_attempted")
                       for item in previews]
            revision = self._latest(db, tenant, store, series)["revision"]
            now = datetime.now(UTC)
            rejected = False
            for item, result in zip(previews, results, strict=True):
                scenario, target = item["scenario"], item["shopify"]
                try:
                    if revision != scenario["revision"] or now >= datetime.fromisoformat(item["expires_at"]):
                        raise ContractError("Revizyon değişti veya önizleme süresi doldu.")
                    if db.execute("SELECT 1 FROM shopify_price_dispatch WHERE shop=? AND variant_gid=? "
                                  "AND verified_at IS NULL", (target["shop"], target["variant_gid"])).fetchone():
                        raise ContractError("Önceki Shopify işlemi doğrulanmadı.")
                    if self.adapter.read(scenario["variant_id"], scenario["currency"]) != target:
                        raise ContractError("Shopify fiyatı veya varyantı önizlemeden sonra değişti.")
                except ContractError as error:
                    result.update(state="rejected", message=str(error))
                    rejected = True
            state = "rejected" if rejected else "running"
            db.execute("UPDATE shopify_price_batch SET state=?,results=?,confirmed_at=? "
                       "WHERE tenant=? AND store=? AND series=? AND id=?",
                       (state, json.dumps(results), now.isoformat(), *scope))
            if rejected:
                return self._result_batch(self._batch(db, scope))

        # The claimed batch is never restarted automatically. Each child also has its own
        # durable one-write journal, so a repeated approval cannot send a mutation again.
        for index, item in enumerate(previews):
            try:
                result = self.apply_price(actor, tenant, store, series, item["proposal_id"],
                                          confirmed=True, proposed_price=item["proposed_price"],
                                          _batch_id=batch_id)
                results[index].update(result)
            except (ContractError, LookupError, PermissionError) as error:
                results[index].update(state="rejected", message=str(error))
            success = results[index]["state"] == "verified"
            state = ("completed" if index + 1 == len(previews) else "running") if success else "stopped"
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                stored = self._batch(db, scope)
                if stored["state"] != "running":
                    # Preserve an in-flight result without re-enabling a fenced parent.
                    db.execute("UPDATE shopify_price_batch SET results=? WHERE tenant=? AND store=? "
                               "AND series=? AND id=?", (json.dumps(results), *scope))
                    return self._result_batch(self._batch(db, scope))
                db.execute("UPDATE shopify_price_batch SET state=?,results=? "
                           "WHERE tenant=? AND store=? AND series=? AND id=?",
                           (state, json.dumps(results), *scope))
            if not success:
                break
        return dict(batch_id=batch_id, state=state, items=results)
