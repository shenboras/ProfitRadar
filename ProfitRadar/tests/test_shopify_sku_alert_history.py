from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from profitradar.live_revision_view import create_server
from profitradar.shopify_order_sync import ShopifyOrders, ShopifyOrderSync
from profitradar.shopify_sku_alert_history import ShopifySkuAlertHistory, _SCHEMA
from .test_shopify_order_sync import SCOPE, SHOP, TestTransport, page, sample


_QUERY = "start=2026-12-22&end=2026-12-22&compare_start=2026-12-23&compare_end=2026-12-23"


class ShopifySkuAlertHistoryTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.database = folder / "orders.sqlite"
        self.costs = folder / "costs.csv"
        self.expenses = folder / "expenses.csv"
        self.costs.write_text("sku,currency,unit_cost,valid_from\nGOOD,TRY,0,2026-12-01\nPARTIAL,TRY,0,2026-12-01\n")
        self.expenses.write_text("order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost\n"
                                 + "".join(f"gid://shopify/Order/{index},TRY,0,0,0,0,0,0\n" for index in range(1, 5)))
        sync = ShopifyOrderSync(self.database)
        sync.grant(*SCOPE)
        transport = TestTransport()
        orders = []
        for index, sku, date in (
                (1, "GOOD", 22), (2, "GOOD", 23), (3, "PARTIAL", 22), (4, "PARTIAL", 23), (5, "PARTIAL", 23)):
            source = sample(index)
            timestamp = f"2026-12-{date}T12:00:00Z"
            source.update(createdAt=timestamp, updatedAt=timestamp)
            line, = source["lineItems"]["nodes"]
            line.update(sku=sku, variant=dict(id=f"gid://shopify/ProductVariant/{1 if sku == 'GOOD' else 2}"))
            if date == 23:
                source["subtotalPriceSet"]["shopMoney"]["amount"] = "90.50"
                source["currentTotalPriceSet"]["shopMoney"]["amount"] = "100.50"
            orders.append(source)
        transport.pages = {None: page(orders)}
        sync.sync(*SCOPE, ShopifyOrders(SHOP, "test-token", opener=transport))

    @contextmanager
    def server(self):
        server, url = create_server(self.database, *SCOPE, None, order_source=(self.database, SHOP),
                                    order_costs=self.costs, order_expenses=self.expenses, enable_alert_history=True)
        with server:
            worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
            worker.start()
            try:
                yield url
            finally:
                server.shutdown()
                worker.join()

    @staticmethod
    def read(url, path=""):
        with urlopen(url + path, timeout=3) as response:
            return response.read().decode()

    @staticmethod
    def check(url, threshold="40", *, origin=None):
        request = Request(url + f"orders-table?{_QUERY}&alert_threshold={threshold}", data=b"", headers={
            "Origin": origin or "http://" + urlsplit(url).netloc,
        })
        with urlopen(request, timeout=4) as response:
            return response.read().decode()

    def test_repeat_parallel_refresh_and_reopen_keep_original_record(self):
        with self.server() as url:
            history = ShopifySkuAlertHistory(self.database)
            page = self.read(url, f"?{_QUERY}&alert_threshold=40")
            self.assertIn("Katkı düşüşü uyarıları", page)
            self.assertEqual(history.activity(*SCOPE, SHOP)[0], [])
            with self.assertRaises(HTTPError) as failure:
                self.check(url, origin="http://other.invalid")
            with closing(failure.exception) as error:
                self.assertEqual(error.code, 403)
            with ThreadPoolExecutor(max_workers=5) as pool:
                list(pool.map(lambda _: self.check(url), range(5)))
            first, = history.activity(*SCOPE, SHOP)[0]
            self.assertEqual((first["sku"], first["threshold"], first["delta"]), ("GOOD", "4000", "-5000"))
            self.check(url, "35")
            self.check(url, "60")
            after, = history.activity(*SCOPE, SHOP)[0]
            self.assertEqual(dict(first), dict(after))
            self.assertEqual(history.activity(*SCOPE, "different.myshopify.com")[0], [])
            other = ("other-user", "another-tenant", SCOPE[2])
            history.grant(*other)
            self.assertEqual(history.activity(*other, SHOP)[0], [])

        with self.server() as url:
            page = self.read(url)
            saved = page.split('id="sku-open-alerts"', 1)[1].split("</section>", 1)[0]
            self.assertEqual(saved.count("<td>GOOD</td>"), 1)
            self.assertNotIn("<td>PARTIAL</td>", saved)
            self.assertIn("<td>40,00 TRY</td>", saved)
            repeated = self.check(url)
            saved_again = repeated.split('id="sku-open-alerts"', 1)[1].split("</section>", 1)[0]
            self.assertEqual(saved_again, saved)


    @staticmethod
    def mark(url, key, action, *, origin=None):
        request = Request(url + "alert-status", data=json.dumps(dict(key=key, action=action)).encode(), headers={
            "Origin": origin or "http://" + urlsplit(url).netloc, "Content-Type": "application/json",
        })
        with urlopen(request, timeout=4) as response:
            return json.load(response)

    def test_read_and_resolve_persist_and_replayed_evaluation_does_not_reopen(self):
        key = ["GOOD", "2026-12-22", "2026-12-22", "2026-12-23", "2026-12-23"]
        with self.server() as url:
            first = self.check(url)
            self.assertIn("Okunmadı", first)
            self.assertIn("Okundu işaretle", first)
            with self.assertRaises(HTTPError) as failure:
                self.mark(url, key, "resolve", origin="http://other.invalid")
            with closing(failure.exception) as error:
                self.assertEqual(error.code, 403)
            with self.assertRaises(HTTPError) as failure:
                self.mark(url, key, "open")
            with closing(failure.exception) as error:
                self.assertEqual(error.code, 409)

            self.assertEqual(self.mark(url, key, "read"), {"saved": True})
            history = ShopifySkuAlertHistory(self.database)
            active, resolved, _ = history.activity(*SCOPE, SHOP)
            self.assertEqual(len(active), 1)
            self.assertEqual(resolved, [])
            read_at = active[0]["read_at"]
            self.assertIsNotNone(read_at)
            refreshed = self.read(url)
            self.assertIn("<td>Okundu</td>", refreshed)
            self.assertNotIn("Okundu işaretle", refreshed)

            self.mark(url, key, "resolve")
            self.mark(url, key, "resolve")
            self.mark(url, key, "read")
            recalculated = self.check(url, "30")
            self.assertIn("Bu dönemlerde eşik aşan uyarılar çözüldü.", recalculated)
            self.assertIn("Açık SKU uyarısı yok.", recalculated)
            active, resolved, _ = history.activity(*SCOPE, SHOP)
            self.assertEqual(active, [])
            self.assertEqual(len(resolved), 1)
            self.assertEqual(resolved[0]["read_at"], read_at)
            resolved_at = resolved[0]["resolved_at"]
            self.assertIsNotNone(resolved_at)
            other = ("other-user", "another-tenant", SCOPE[2])
            history.grant(*other)
            with self.assertRaises(LookupError):
                history.mark(*other, SHOP, key=key, action="resolve")

        with self.server() as url:
            self.check(url, "25")
            refreshed = self.read(url)
            self.assertIn("Açık SKU uyarısı yok.", refreshed)
            self.assertIn("<td>Çözüldü</td>", refreshed)
            reopened = ShopifySkuAlertHistory(self.database)
            active, resolved, _ = reopened.activity(*SCOPE, SHOP)
            self.assertEqual(active, [])
            self.assertEqual(len(resolved), 1)
            self.assertEqual(resolved[0]["resolved_at"], resolved_at)
            self.assertEqual(resolved[0]["threshold"], "4000")

    def test_preexisting_alert_is_retained_as_unread(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.executescript(_SCHEMA)
            db.execute("INSERT INTO shopify_sku_alert VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                *SCOPE[1:], SHOP, "LEGACY", "2026-12-21", "2026-12-21", "2026-12-22", "2026-12-22",
                "UTC", "4000", "-5000", "Satış adedi", "-5000", "2026-12-27T01:00:00.000000+00:00",
            ))
        with self.server() as url:
            refreshed = self.read(url)
            self.assertIn("<td>LEGACY</td>", refreshed)
            self.assertIn("<td>Okunmadı</td>", refreshed)
            reopened = ShopifySkuAlertHistory(self.database)
            active, history, _ = reopened.activity(*SCOPE, SHOP)
            self.assertEqual(history, [])
            self.assertEqual(len(active), 1)
            self.assertIsNone(active[0]["read_at"])
            self.assertIsNone(active[0]["resolved_at"])
