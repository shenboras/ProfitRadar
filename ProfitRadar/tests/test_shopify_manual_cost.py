from contextlib import closing
from datetime import date
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json

from profitradar.live_revision_view import create_server
from profitradar.shopify_order_contribution import with_manual_costs
from profitradar.shopify_manual_cost import ShopifyManualCosts
from profitradar.shopify_order_sync import ShopifyOrders, ShopifyOrderSync
from .test_shopify_order_sync import SCOPE, SHOP, TestTransport, page, sample


class ManualOrderCostTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "orders.sqlite"
        self.costs = Path(temp.name) / "costs.csv"
        self.expenses = Path(temp.name) / "expenses.csv"
        self.costs.write_text("sku,currency,unit_cost,valid_from\n0001,TRY,35.00,2026-12-24\n")
        self.expenses.write_text("order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost\n"
                                 "gid://shopify/Order/10,TRY,10,5,0,0,0,0\n"
                                 "gid://shopify/Order/11,TRY,10,5,0,0,0,0\n"
                                 "gid://shopify/Order/12,TRY,10,5,0,0,0,0\n")
        sync = ShopifyOrderSync(self.database)
        sync.grant(*SCOPE)
        transport = TestTransport()
        before = sample(10)
        affected = sample(11) | {"createdAt": "2026-12-23T12:00:00Z", "updatedAt": "2026-12-23T13:00:00Z"}
        after = sample(12) | {"createdAt": "2026-12-24T12:00:00Z", "updatedAt": "2026-12-24T13:00:00Z"}
        transport.pages = {None: page([before, affected, after])}
        sync.sync(*SCOPE, ShopifyOrders(SHOP, "fixture", opener=transport))
        self.manual = ShopifyManualCosts(self.database)
        self.payload = dict(order_gid="gid://shopify/Order/11", line_gid="gid://shopify/LineItem/3",
                            valid_from="2026-12-23", unit_cost="40,00")
        server, self.url = create_server(self.database, *SCOPE, None, order_source=(self.database, SHOP),
                                         order_costs=self.costs, order_expenses=self.expenses, enable_order_costs=True)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def post(self, payload, *, expected=200, origin=None, endpoint="order-cost"):
        request = Request(self.url + endpoint, data=json.dumps(payload).encode(), headers={
            "Content-Type": "application/json", "Origin": origin or "http://" + urlsplit(self.url).netloc,
        })
        if expected != 200:
            with self.assertRaises(HTTPError) as failure:
                urlopen(request, timeout=3)
            with closing(failure.exception) as error:
                self.assertEqual(error.code, expected)
                return error.read().decode()
        with urlopen(request, timeout=3) as result:
            return json.load(result)

    def read(self):
        with urlopen(self.url + "orders-table", timeout=3) as result:
            return result.read().decode()

    def test_save_recalculates_only_covered_orders_and_survives_reopen(self):
        self.assertNotIn("Maliyeti kaydet", self.read())
        self.post(self.payload, expected=403)
        self.manual.grant_cost_approval(*SCOPE)
        self.assertIn("Maliyeti kaydet", self.read())
        self.post(self.payload, expected=403, origin="http://other.invalid")
        self.post(self.payload | {"valid_from": "2026-12-24"}, expected=409)
        self.post(self.payload | {"line_gid": "gid://shopify/LineItem/99"}, expected=404)
        self.assertEqual(self.post(self.payload), {"created": True})
        self.assertEqual(self.post(self.payload), {"created": False})
        self.post(self.payload | {"unit_cost": "41"}, expected=409)
        rows = self.read().split("</tr>")
        self.assertIn("35,50 TRY", next(row for row in rows if "<td>11</td>" in row))
        self.assertIn("45,50 TRY", next(row for row in rows if "<td>12</td>" in row))
        self.assertIn("Eksik SKU maliyeti", next(row for row in rows if "<td>10</td>" in row))
        reopened = ShopifyManualCosts(self.database)
        self.assertEqual(reopened.versions(*SCOPE, SHOP), {("0001", "TRY"): [(date(2026, 12, 23), 4000)]})
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("DELETE FROM cost_approver WHERE actor=?", (SCOPE[0],))
        self.post(self.payload, expected=403)

    def test_expenses_require_every_amount_and_recalculate_with_explicit_zero(self):
        order = "gid://shopify/Order/12"
        original = self.expenses.read_text()
        self.expenses.write_text(original.replace("gid://shopify/Order/12,TRY,10,5,0,0,0,0\n", ""))
        payload = dict(order_gid=order, shipping_cost="10,00", fees="5", ads="0", other_cost="0")

        def save(values, **kwargs):
            return self.post(values, endpoint="order-expenses", **kwargs)

        def order_row():
            return next(row for row in self.read().split("</tr>") if "<td>12</td>" in row)

        self.assertIn("Sipariş giderleri eksik.", order_row())
        self.assertNotIn("60,50 TRY", order_row())
        save(payload, expected=403)
        self.manual.grant_cost_approval(*SCOPE)
        save(payload, expected=403, origin="http://other.invalid")
        self.assertIn('name="ads"', self.read())
        for field in ("shipping_cost", "fees", "ads", "other_cost"):
            with self.subTest(field=field):
                self.assertIn("boş bırakılamaz", save(payload | {field: ""}, expected=409))
        save({key: value for key, value in payload.items() if key != "ads"}, expected=409)
        save(payload | {"shipping_cost": "-1"}, expected=409)
        save(payload | {"order_gid": "gid://shopify/Order/99"}, expected=404)
        self.assertEqual(self.manual.expenses(*SCOPE, SHOP), {})
        self.assertIn("Sipariş giderleri eksik.", order_row())
        self.assertEqual(save(payload), {"created": True})
        self.assertEqual(save(payload), {"created": False})
        save(payload | {"ads": "4"}, expected=409)
        self.assertIn("45,50 TRY", order_row())
        self.assertNotIn("Sipariş giderleri eksik.", order_row())
        reopened = ShopifyManualCosts(self.database)
        self.assertEqual(reopened.expenses(*SCOPE, SHOP)[order].ads, 0)

        other_actor = "operator-b", "tenant-b", SCOPE[2]
        reopened.grant(*other_actor)
        self.assertEqual(reopened.expenses(*other_actor, SHOP), {})

        self.expenses.write_text(original.replace("gid://shopify/Order/12,TRY,10,5,0,0,0,0",
                                                  "gid://shopify/Order/12,TRY,10,5,5,0,0,0"))
        self.assertIn("40,50 TRY", order_row())
        self.assertIn("CSV’de zaten kayıtlı", save(payload, expected=409))

    def test_manual_interval_does_not_override_or_resume_after_known_cost(self):
        key = "A", "TRY"
        start, next_cost, end = date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 5)
        self.assertEqual(with_manual_costs({key: [(next_cost, end, 100)]}, {key: [(start, 80)]})[key],
                         [(next_cost, end, 100), (start, next_cost, 80)])
