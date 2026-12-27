"""Keep the first observed SKU alert for a scoped pair of comparison periods."""

from datetime import UTC, datetime

from .contracts import ContractError, day, identifier
from .tenant_pilot import TenantPilot

_SCHEMA = """
CREATE TABLE IF NOT EXISTS shopify_sku_alert (
    tenant TEXT NOT NULL, store TEXT NOT NULL, shop TEXT NOT NULL, sku TEXT NOT NULL,
    first_start TEXT NOT NULL, first_end TEXT NOT NULL, second_start TEXT NOT NULL, second_end TEXT NOT NULL,
    timezone TEXT NOT NULL, threshold TEXT NOT NULL, delta TEXT NOT NULL, reason TEXT NOT NULL,
    impact TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY (tenant,store,shop,sku,first_start,first_end,second_start,second_end)
);
CREATE INDEX IF NOT EXISTS shopify_sku_alert_recent ON shopify_sku_alert (tenant,store,shop,recorded_at);
"""


class ShopifySkuAlertHistory(TenantPilot):
    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(shopify_sku_alert)")}
            if "read_at" not in columns:
                db.execute("ALTER TABLE shopify_sku_alert ADD COLUMN read_at TEXT")
            if "resolved_at" not in columns:
                db.execute("ALTER TABLE shopify_sku_alert ADD COLUMN resolved_at TEXT")

    def record(self, actor, tenant, store, shop, *, first, second, timezone, threshold, alerts):
        if not alerts:
            return
        periods = tuple(value.isoformat() for value in (*first, *second))
        now = datetime.now(UTC).isoformat(timespec="microseconds")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            db.executemany(
                "INSERT INTO shopify_sku_alert (tenant,store,shop,sku,first_start,first_end,second_start,second_end,"
                "timezone,threshold,delta,reason,impact,recorded_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(tenant,store,shop,sku,first_start,first_end,second_start,second_end) DO NOTHING",
                [(tenant, store, shop, sku, *periods, timezone, str(threshold), str(delta), reason, str(impact), now)
                 for sku, delta, reason, impact in alerts],
            )

    def mark(self, actor, tenant, store, shop, *, key, action):
        if not isinstance(key, list) or len(key) != 5 or action not in ("read", "resolve"):
            raise ContractError("Geçersiz SKU uyarısı veya durum işlemi.")
        sku = identifier(key[0], "sku")
        periods = tuple(day(value, "period").isoformat() for value in key[1:])
        now = datetime.now(UTC).isoformat(timespec="microseconds")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            result = db.execute(
                "UPDATE shopify_sku_alert SET read_at=COALESCE(read_at, ?), "
                "resolved_at=COALESCE(resolved_at, ?) "
                "WHERE tenant=? AND store=? AND shop=? AND sku=? AND first_start=? AND first_end=? "
                "AND second_start=? AND second_end=?",
                (now, now if action == "resolve" else None, tenant, store, shop, sku, *periods),
            )
            if result.rowcount != 1:
                raise LookupError("SKU uyarısı bulunamadı.")

    def activity(self, actor, tenant, store, shop, *, periods=None):
        scope = tenant, store, shop
        with self._connect() as db:
            db.execute("BEGIN")
            self._authorize(db, actor, tenant, store)
            query = "SELECT * FROM shopify_sku_alert WHERE tenant=? AND store=? AND shop=?"
            active = db.execute(
                query + " AND resolved_at IS NULL ORDER BY read_at IS NOT NULL, recorded_at DESC, sku", scope
            ).fetchall()
            history = db.execute(
                query + " AND resolved_at IS NOT NULL ORDER BY resolved_at DESC, sku LIMIT 50", scope
            ).fetchall()
            resolved_skus = set()
            if periods is not None:
                resolved_skus = {row["sku"] for row in db.execute(
                    "SELECT sku FROM shopify_sku_alert WHERE tenant=? AND store=? AND shop=? AND first_start=? "
                    "AND first_end=? AND second_start=? AND second_end=? AND resolved_at IS NOT NULL",
                    (*scope, *(value.isoformat() for value in periods)),
                )}
            return active, history, resolved_skus
