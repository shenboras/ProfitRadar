from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from profitradar.live_revision_view import create_server
from profitradar.shopify_manual_cost import ShopifyManualCosts
from profitradar.shopify_order_csv import CSV_SCOPE, CSV_SHOP
from profitradar.shopify_order_sync import read_order_snapshots, ShopifyOrderSync
from profitradar.shopify_sku_alert_history import ShopifySkuAlertHistory

_FIXTURE = Path(__file__).parent / "fixtures" / "shopify_seller_orders_anonymous.csv"


class ShopifySellerCsvTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "seller.sqlite"
        service = ShopifyOrderSync(self.database)
        service.grant(*CSV_SCOPE)
        ShopifyManualCosts(self.database).grant_cost_approval(*CSV_SCOPE)
        server, self.url = create_server(
            self.database, *CSV_SCOPE, None, order_source=(self.database, CSV_SHOP),
            enable_order_costs=True, enable_alert_history=True, enable_order_csv=True,
        )
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def call(self, path, *, data=None, origin=None, content_type="application/json"):
        body = json.dumps(data).encode() if isinstance(data, dict) else data
        headers = {"Origin": origin or "http://" + urlsplit(self.url).netloc, "Content-Type": content_type}
        request = Request(self.url + path, data=body, headers=headers)
        with urlopen(request, timeout=4) as response:
            raw = response.read().decode()
            return json.loads(raw) if response.headers.get_content_type() == "application/json" else raw

    def upload(self, content, **kwargs):
        return self.call("orders-import", data=content, content_type="text/csv", **kwargs)

    def test_anonymous_shopify_csv_to_first_contribution_alert(self):
        csv = _FIXTURE.read_bytes()
        self.assertIn("Anonim Shopify sipariş CSV’si", self.call(""))
        self.assertEqual(self.upload(csv), dict(created=3, updated=0, unchanged=0))
        self.assertEqual(self.upload(csv), dict(created=0, updated=0, unchanged=3))
        snapshots = read_order_snapshots(self.database, *CSV_SCOPE, CSV_SHOP)
        source = next(order for order in snapshots if order["external_id"] == "#201")
        self.assertEqual([line["sku"] for line in source["lines"]], ["MUG", "MUG"])
        self.assertEqual(source["totals"]["current_tax"]["minor_units"], "10000")
        self.assertIn("Eksik SKU maliyeti", self.call("orders-table"))

        self.call("order-cost", data=dict(order_gid="#201", line_gid="201-1",
                                          valid_from="2026-12-22", unit_cost="40"))
        for order in ("#201", "#202"):
            self.call("order-expenses", data=dict(order_gid=order, shipping_cost="10", fees="5", ads="15", other_cost="0"))
        query = "start=2026-12-22&end=2026-12-22&compare_start=2026-12-23&compare_end=2026-12-23"
        result = self.call(f"orders-table?{query}", data=b"")
        self.assertIn("<td>Toplam katkı</td><td>390,00 TRY</td><td>180,00 TRY</td><td>−210,00 TRY</td>", result)
        self.assertIn("<td>TRY</td><td>−210,00 TRY</td><td>−210,00 TRY</td><td>0,00 TRY</td>", result)
        alert, = ShopifySkuAlertHistory(self.database).activity(*CSV_SCOPE, CSV_SHOP)[0]
        self.assertEqual((alert["sku"], alert["delta"], alert["reason"], alert["impact"]),
                         ("MUG", "-21000", "Satış adedi", "-19500"))
        self.assertIn("Eksik SKU maliyeti", result)
        self.assertEqual(read_order_snapshots(self.database, *CSV_SCOPE, "nexvora-test.myshopify.com"), [])

    def test_rejects_extra_columns_cross_origin_and_conflicts_without_partial_writes(self):
        content = _FIXTURE.read_bytes()
        personal = content.replace(b"Name,Created at", b"Email,Name,Created at", 1)
        with self.assertRaises(HTTPError) as blocked:
            self.upload(personal)
        with closing(blocked.exception) as error:
            self.assertEqual(error.code, 409)
            self.assertIn("izin verilen", error.read().decode())
        with self.assertRaises(HTTPError) as blocked:
            self.upload(content, origin="http://different.invalid")
        with closing(blocked.exception) as error:
            self.assertEqual(error.code, 403)
        self.assertEqual(read_order_snapshots(self.database, *CSV_SCOPE, CSV_SHOP), [])
        self.upload(content)
        changed = content.replace(b"500.00", b"510.00", 1) + content.splitlines(keepends=True)[-1].replace(b"#203", b"#204")
        with self.assertRaises(HTTPError) as blocked:
            self.upload(changed)
        with closing(blocked.exception) as error:
            self.assertEqual(error.code, 409)
        self.assertEqual(len(read_order_snapshots(self.database, *CSV_SCOPE, CSV_SHOP)), 3)
