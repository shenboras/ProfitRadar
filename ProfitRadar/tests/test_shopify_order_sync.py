from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from profitradar.shopify_order_sync import ShopifyOrders, ShopifyOrderSync
from profitradar.shopify_prices import ShopifyError


SHOP = "nexvora-test.myshopify.com"
SCOPE = "operator", "tenant-a", "test"


def page(nodes, cursor=None):
    return dict(nodes=nodes, pageInfo=dict(hasNextPage=cursor is not None, endCursor=cursor))


def sample(number):
    order = dict(id=f"gid://shopify/Order/{number}", test=True,
                 createdAt="2026-12-22T18:30:00+03:00", updatedAt="2026-12-22T19:00:00+03:00",
                 cancelledAt=None, taxesIncluded=True, displayFinancialStatus="PAID",
                 lineItems=page([dict(id="gid://shopify/LineItem/3", sku="0001", quantity=2,
                                      currentQuantity=2, variant=dict(id="gid://shopify/ProductVariant/7"))]))
    for field, value in [("subtotalPriceSet", "140.500"), ("totalShippingPriceSet", "10.00"),
                         ("currentTotalPriceSet", "150.50"), ("currentTotalTaxSet", "20.00"),
                         ("totalRefundedSet", "0.00")]:
        order[field] = dict(shopMoney=dict(currencyCode="TRY", amount=value))
    return order


class TestTransport:
    def __init__(self):
        self.pages = {None: page([sample(10)])}
        self.development = True
        self.queries = []
        self.line_page = None

    def open(self, request, **kwargs):
        data = json.loads(request.data)
        query = data["query"].strip()
        self.queries.append((query, data["variables"]))
        assert query.startswith("query ")
        assert request.full_url.startswith(f"https://{SHOP}/")
        if query.startswith("query OrderImportShop"):
            payload = dict(shop=dict(myshopifyDomain=SHOP, plan=dict(partnerDevelopment=self.development)))
        elif query.startswith("query OrderImportLines("):
            payload = dict(order=self.line_page)
        else:
            cursor = data["variables"]["after"]
            if cursor not in self.pages:
                return BytesIO(b'{"errors":[{"message":"unavailable"}]}')
            payload = dict(orders=self.pages[cursor])
        return BytesIO(json.dumps(dict(data=payload)).encode())


class ShopifyOrderSyncTests(TestCase):
    def setUp(self):
        state = TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.database = Path(state.name) / "orders.sqlite"
        self.service = ShopifyOrderSync(self.database)
        self.service.grant(*SCOPE)
        self.transport = TestTransport()
        self.adapter = ShopifyOrders(SHOP, "test-token", opener=self.transport)

    def sync(self):
        return self.service.sync(*SCOPE, self.adapter)

    def test_pages_repeat_and_reopen_without_duplicate_orders(self):
        order = sample(10)
        order["lineItems"]["pageInfo"].update(hasNextPage=True, endCursor="lines-next")
        self.transport.line_page = dict(id=order["id"], test=True, updatedAt=order["updatedAt"],
                                        lineItems=page([dict(id="gid://shopify/LineItem/4", sku=None, quantity=1,
                                                             currentQuantity=0, variant=None)]))
        self.transport.pages = {None: page([order], "next"), "next": page([order, sample(11)])}
        self.assertEqual(self.sync(), dict(created=2, updated=0, unchanged=0))
        self.service = ShopifyOrderSync(self.database)
        self.assertEqual(self.sync(), dict(created=0, updated=0, unchanged=2))
        orders = self.service.orders(*SCOPE, SHOP)
        self.assertEqual(len(orders), 2)
        self.assertEqual(orders[0]["totals"]["original_subtotal"]["minor_units"], "14050")
        self.assertEqual([line["sku"] for line in orders[0]["lines"]], ["0001", None])
        self.assertIn("test:true", self.transport.queries[1][0])

    def test_updates_same_order_and_ignores_older_version(self):
        self.sync()
        latest = deepcopy(self.transport.pages[None]["nodes"][0])
        latest["updatedAt"] = "2026-12-22T20:00:00+03:00"
        latest["currentTotalPriceSet"]["shopMoney"]["amount"] = "130.50"
        self.transport.pages[None] = page([latest])
        self.assertEqual(self.sync(), dict(created=0, updated=1, unchanged=0))
        self.transport.pages[None] = page([sample(10)])
        self.assertEqual(self.sync(), dict(created=0, updated=0, unchanged=1))
        saved, = self.service.orders(*SCOPE, SHOP)
        self.assertEqual(saved["totals"]["current_total"]["minor_units"], "13050")

    def test_no_partial_import_on_page_error_and_no_non_test_orders(self):
        self.sync()
        self.transport.pages = {None: page([sample(11)], "unavailable")}
        with self.assertRaises(ShopifyError):
            self.sync()
        order = sample(12)
        order["test"] = False
        self.transport.pages = {None: page([order])}
        with self.assertRaises(ShopifyError):
            self.sync()
        self.assertEqual(len(self.service.orders(*SCOPE, SHOP)), 1)

    def test_concurrent_replay_and_scope(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            stats = list(pool.map(lambda _: self.sync(), range(4)))
        self.assertEqual(sum(result["created"] for result in stats), 1)
        count = len(self.transport.queries)
        with self.assertRaises(PermissionError):
            self.service.sync("other", *SCOPE[1:], self.adapter)
        self.assertEqual(len(self.transport.queries), count)
        other = "other", "tenant-b", SCOPE[2]
        self.service.grant(*other)
        self.assertEqual(self.service.orders(*other, SHOP), [])
        self.transport.development = False
        with self.assertRaises(ShopifyError):
            self.sync()
        self.assertEqual(len(self.transport.queries), count + 1)


class ShopifyOrderViewTests(TestCase):
    def test_live_orders_only_empty_import_repeat_and_access(self):
        from contextlib import closing
        import sqlite3
        from threading import Thread
        from urllib.error import HTTPError
        from urllib.request import Request, urlopen

        from profitradar.live_revision_view import create_server

        with TemporaryDirectory() as state:
            database = Path(state) / "orders.sqlite"
            service = ShopifyOrderSync(database)
            service.grant(*SCOPE)
            service.grant("other", "tenant-b", SCOPE[2])
            adapter = ShopifyOrders(SHOP, "test-token", opener=TestTransport())
            service.sync("other", "tenant-b", SCOPE[2], adapter)
            server, url = create_server(database, *SCOPE, None, order_source=(database, SHOP))
            with server:
                worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
                worker.start()
                try:
                    def read(suffix=""):
                        with urlopen(url + suffix, timeout=3) as response:
                            return response.read().decode()

                    self.assertIn("Henüz Shopify test siparişi aktarılmadı.", read())
                    self.assertIn("Henüz Shopify test siparişi aktarılmadı.", read("orders-table"))
                    self.assertEqual(service.sync(*SCOPE, adapter)["created"], 1)
                    self.assertEqual(service.sync(*SCOPE, adapter)["created"], 0)
                    table = read("orders-table")
                    self.assertEqual(table.count("<td>10</td>"), 1)
                    self.assertIn("Ödendi", table)
                    self.assertIn("150,50 TRY", table)
                    self.assertIn(table, read())
                    for request in (Request(url + "orders-table", data=b"{}"),
                                    Request(url + "orders-table?tenant=tenant-b")):
                        with self.assertRaises(HTTPError) as rejected:
                            urlopen(request, timeout=3)
                        with closing(rejected.exception) as error:
                            self.assertEqual(error.code, 404)
                    with closing(sqlite3.connect(database)) as db, db:
                        db.execute("DELETE FROM membership WHERE actor=?", (SCOPE[0],))
                    with self.assertRaises(HTTPError) as revoked:
                        read("orders-table")
                    with closing(revoked.exception) as error:
                        self.assertEqual(error.code, 403)
                finally:
                    server.shutdown()
                    worker.join()
