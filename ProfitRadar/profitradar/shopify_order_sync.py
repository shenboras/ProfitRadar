"""Read-only Shopify test orders for the tenant-scoped ProfitRadar pilot."""

from contextlib import closing
from datetime import UTC, datetime
import json
from pathlib import Path
import re
import sqlite3
from time import sleep

from .i18n import InputError
from .reader import PRECISION, parse_amount
from .shopify_prices import ShopifyError, _ShopifyGraphQL
from .tenant_pilot import TenantPilot

PILOT_SCOPE = "local-pilot-operator", "nexvora", "nexvora-test"
_STORE = "query OrderImportShop { shop { myshopifyDomain plan { partnerDevelopment } } }"
_LINE_FIELDS = "id sku quantity currentQuantity variant { id }"
_PAGE_INFO = "pageInfo { hasNextPage endCursor }"
_ORDERS = """
query OrderImport($after: String) {
  orders(first: 25, after: $after, sortKey: ID, query: "test:true") {
    nodes {
      id test createdAt updatedAt cancelledAt taxesIncluded displayFinancialStatus
      subtotalPriceSet { shopMoney { amount currencyCode } }
      totalShippingPriceSet { shopMoney { amount currencyCode } }
      currentTotalPriceSet { shopMoney { amount currencyCode } }
      currentTotalTaxSet { shopMoney { amount currencyCode } }
      totalRefundedSet { shopMoney { amount currencyCode } }
      lineItems(first: 25) { nodes { %s } %s }
    }
    %s
  }
}
""" % (_LINE_FIELDS, _PAGE_INFO, _PAGE_INFO)
_LINES = """
query OrderImportLines($id: ID!, $after: String) {
  order(id: $id) {
    id updatedAt test
    lineItems(first: 25, after: $after) { nodes { %s } %s }
  }
}
""" % (_LINE_FIELDS, _PAGE_INFO)
_SCHEMA = """
CREATE TABLE IF NOT EXISTS shopify_test_order (
    tenant TEXT NOT NULL, store TEXT NOT NULL, shop TEXT NOT NULL, gid TEXT NOT NULL,
    updated_at TEXT NOT NULL, snapshot TEXT NOT NULL,
    PRIMARY KEY (tenant, store, shop, gid)
);
"""
_TOTALS = {
    "subtotalPriceSet": "original_subtotal",
    "totalShippingPriceSet": "original_shipping",
    "currentTotalPriceSet": "current_total",
    "currentTotalTaxSet": "current_tax",
    "totalRefundedSet": "refunded",
}


def _gid(value, kind):
    if not isinstance(value, str) or not re.fullmatch(rf"gid://shopify/{kind}/[0-9]+", value):
        raise ValueError
    return value


def _timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError
    return stamp.astimezone(UTC).isoformat(timespec="microseconds")


def _money(value):
    amount = value["shopMoney"]["amount"]
    currency = value["shopMoney"]["currencyCode"]
    if "." in amount:
        amount = amount.rstrip("0").rstrip(".")
    units = parse_amount(amount, PRECISION[currency], "shopMoney")
    return dict(currency=currency, minor_units=str(units))


def _pages(first, fetch, *, limit):
    page = first
    cursors = set()
    for _ in range(limit):
        if not isinstance(page["nodes"], list):
            raise ValueError
        yield from page["nodes"]
        info = page["pageInfo"]
        if info["hasNextPage"] is False:
            return
        cursor = info["endCursor"]
        if info["hasNextPage"] is not True or not isinstance(cursor, str) or not cursor or cursor in cursors:
            raise ValueError
        cursors.add(cursor)
        if len(cursors) < limit:
            page = fetch(cursor)
    raise ShopifyError("Shopify test senkronizasyonu sayfa sınırını aştı.")


class ShopifyOrders(_ShopifyGraphQL):
    def _lines(self, order, order_id):
        def fetch(cursor):
            current = self._graphql(_LINES, {"id": order_id, "after": cursor})["order"]
            if (current["id"], current["updatedAt"], current["test"]) != (order_id, order["updatedAt"], True):
                raise ShopifyError("Sipariş aktarım sırasında değişti. Tekrar senkronize edin.")
            return current["lineItems"]

        result = {}
        for row in _pages(order["lineItems"], fetch, limit=20):
            line_id = _gid(row["id"], "LineItem")
            variant = row["variant"]
            quantity, current = row["quantity"], row["currentQuantity"]
            if (type(quantity) is not int or type(current) is not int or not 0 <= current <= quantity
                    or line_id in result or (row["sku"] is not None and not isinstance(row["sku"], str))):
                raise ValueError
            result[line_id] = dict(external_id=line_id, sku=row["sku"], quantity=quantity, current_quantity=current,
                                   variant_id=_gid(variant["id"], "ProductVariant") if variant is not None else None)
        return [result[key] for key in sorted(result)]

    def snapshots(self):
        try:
            shop = self._graphql(_STORE, {})["shop"]
            if shop["myshopifyDomain"] != self.shop or shop["plan"]["partnerDevelopment"] is not True:
                raise ShopifyError("Shopify geliştirme mağazası doğrulanamadı.")

            def fetch(cursor):
                return self._graphql(_ORDERS, {"after": cursor})["orders"]

            for row in _pages(fetch(None), fetch, limit=20):
                if row["test"] is not True:
                    raise ShopifyError("Shopify yanıtında test kapsamı dışında sipariş bulundu.")
                order_id = _gid(row["id"], "Order")
                if type(row["taxesIncluded"]) is not bool:
                    raise ValueError
                totals = {name: _money(row[key]) for key, name in _TOTALS.items()}
                if len({total["currency"] for total in totals.values()}) != 1:
                    raise ValueError
                yield dict(external_id=order_id, created_at=_timestamp(row["createdAt"]),
                           updated_at=_timestamp(row["updatedAt"]),
                           cancelled_at=_timestamp(row["cancelledAt"]) if row["cancelledAt"] is not None else None,
                           taxes_included=row["taxesIncluded"], financial_status=row["displayFinancialStatus"],
                           totals=totals, lines=self._lines(row, order_id))
        except ShopifyError:
            raise
        except (KeyError, TypeError, ValueError, AttributeError, InputError):
            raise ShopifyError("Shopify sipariş verisi doğrulanamadı.") from None


class ShopifyOrderSync(TenantPilot):
    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def sync(self, actor, tenant, store, adapter):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
        snapshots = {}
        for order in adapter.snapshots():
            key = order["external_id"]
            previous = snapshots.get(key)
            if previous and previous["updated_at"] == order["updated_at"] and previous != order:
                raise ShopifyError("Aynı Shopify sürümü için farklı sipariş bilgisi geldi.")
            if previous is None or previous["updated_at"] < order["updated_at"]:
                snapshots[key] = order

        counts = dict(created=0, updated=0, unchanged=0)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            for gid, order in snapshots.items():
                key = tenant, store, adapter.shop, gid
                current = db.execute(
                    "SELECT updated_at, snapshot FROM shopify_test_order WHERE tenant=? AND store=? AND shop=? AND gid=?",
                    key,
                ).fetchone()
                payload = json.dumps(order, ensure_ascii=False, sort_keys=True)
                updated = order["updated_at"]
                if current is None:
                    db.execute("INSERT INTO shopify_test_order VALUES (?,?,?,?,?,?)", (*key, updated, payload))
                    counts["created"] += 1
                elif updated > current["updated_at"]:
                    db.execute("UPDATE shopify_test_order SET updated_at=?, snapshot=? "
                               "WHERE tenant=? AND store=? AND shop=? AND gid=?", (updated, payload, *key))
                    counts["updated"] += 1
                else:
                    if updated == current["updated_at"] and payload != current["snapshot"]:
                        raise ShopifyError("Kayıtlı Shopify sipariş sürümüyle yeni veri uyuşmuyor.")
                    counts["unchanged"] += 1
        return counts

    def orders(self, actor, tenant, store, shop):
        with self._connect() as db:
            self._authorize(db, actor, tenant, store)
            return _orders(db, tenant, store, shop)


def _orders(db, tenant, store, shop):
    rows = db.execute("SELECT snapshot FROM shopify_test_order WHERE tenant=? AND store=? AND shop=? "
                      "ORDER BY updated_at DESC,gid", (tenant, store, shop))
    return [json.loads(row["snapshot"]) for row in rows]


def read_order_snapshots(database, actor, tenant, store, shop):
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        TenantPilot._authorize(db, actor, tenant, store)
        return _orders(db, tenant, store, shop)


def run_pilot(database, adapter, *, watch=False):
    scope = PILOT_SCOPE
    service = ShopifyOrderSync(database)
    service.grant(*scope)
    first = service.sync(*scope, adapter)
    print(f"İlk aktarım · {first['created']} yeni, {first['updated']} güncel, {first['unchanged']} aynı.")
    result = service.sync(*scope, adapter)
    print(f"Tekrar aktarım · {result['created']} yeni, {result['updated']} güncel, {result['unchanged']} aynı.")
    count = len(service.orders(*scope, adapter.shop))
    print(f"ProfitRadar yerel sipariş kaydı: {count}.")
    if count and first["created"] + first["updated"] + first["unchanged"] and result["unchanged"] and not (
            result["created"] or result["updated"]):
        print("CANLI SİPARİŞ TEKRARI DOĞRULANDI.")
    elif not count:
        print("Tekrar doğrulaması için test mağazasında en az bir test siparişi gerekli.")
    else:
        print("İki okuma arasında veri değişti. Tekrar doğrulaması için aracı yeniden çalıştırın.")
    if watch:
        print("Otomatik aktarım açık. Durdurmak için Control+C.")
        while True:
            sleep(60)
            try:
                result = service.sync(*scope, adapter)
                print(f"Aktarım · {result['created']} yeni, {result['updated']} güncel, {result['unchanged']} aynı.")
            except ShopifyError as error:
                print(f"Aktarım bekliyor. {error}")
