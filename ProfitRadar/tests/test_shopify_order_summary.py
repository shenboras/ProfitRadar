from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.request import urlopen

from profitradar.live_revision_view import create_server
from profitradar.shopify_order_sync import ShopifyOrders, ShopifyOrderSync
from .test_shopify_order_sync import SHOP, SCOPE, TestTransport, page, sample


class ShopifyOrderSummaryTests(TestCase):
    def setUp(self):
        state = TemporaryDirectory()
        self.addCleanup(state.cleanup)
        directory = Path(state.name)
        database = directory / "orders.sqlite"
        costs = directory / "costs.csv"
        expenses = directory / "expenses.csv"
        costs.write_text("sku,currency,unit_cost,valid_from\n0001,TRY,35.00,2026-12-01\n0001,EUR,30.00,2026-12-01\n")
        expenses.write_text("order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost\n"
                            "gid://shopify/Order/10,TRY,10,2,0,0,0,0\n"
                            "gid://shopify/Order/11,TRY,10,5,0,0,0,0\n"
                            "gid://shopify/Order/13,TRY,10,5,0,0,0,0\n"
                            "gid://shopify/Order/14,EUR,0,0,0,0,0,0\n")
        sync = ShopifyOrderSync(database)
        sync.grant(*SCOPE)
        transport = TestTransport()
        orders = []
        for number, timestamp in [(10, "2026-12-22T20:59:59Z"), (11, "2026-12-22T21:00:00Z"),
                                  (12, "2026-12-23T12:00:00Z"), (13, "2026-12-23T16:00:00Z"),
                                  (14, "2026-12-23T20:59:59Z")]:
            orders.append(sample(number) | {"createdAt": timestamp, "updatedAt": timestamp})
        orders[0]["lineItems"]["nodes"][0].update(quantity=1, currentQuantity=1)
        orders[0]["subtotalPriceSet"]["shopMoney"]["amount"] = "160.50"
        orders[0]["currentTotalPriceSet"]["shopMoney"]["amount"] = "170.50"
        orders[3]["lineItems"]["nodes"][0]["sku"] = "UNKNOWN"
        second_missing = "2026-12-22T19:00:00Z"
        orders.append(sample(15) | {"createdAt": second_missing, "updatedAt": second_missing})
        for value in orders[4].values():
            if isinstance(value, dict) and "shopMoney" in value:
                value["shopMoney"]["currencyCode"] = "EUR"
        transport.pages = {None: page(orders)}
        sync.sync(*SCOPE, ShopifyOrders(SHOP, "fixture", opener=transport))
        server, self.url = create_server(database, *SCOPE, None, order_source=(database, SHOP),
                                         order_costs=costs, order_expenses=expenses, order_timezone="Europe/Istanbul")
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def read(self, suffix):
        with urlopen(self.url + suffix, timeout=3) as response:
            return response.read().decode()

    def test_inclusive_store_date_currency_totals_and_excluded_rows(self):
        fragment = self.read("orders-table?start=2026-12-23&end=2026-12-23")
        summary, detail = fragment.split('<div id="included-orders">')
        included, excluded = detail.split('<div id="excluded-orders">')
        self.assertIn("4 sipariş · 2 dahil · 2 özet dışı", summary)
        self.assertIn("<td>TRY</td><td>1</td><td>130,50 TRY</td><td>70,00 TRY</td><td>15,00 TRY</td><td>45,50 TRY</td>", summary)
        self.assertIn("<td>EUR</td><td>1</td><td>130,50 EUR</td><td>60,00 EUR</td><td>0,00 EUR</td><td>70,50 EUR</td>", summary)
        self.assertIn("<td>11</td>", included)
        self.assertIn("<td>14</td>", included)
        self.assertNotIn("<td>10</td>", fragment)
        self.assertIn("<td>12</td>", excluded)
        self.assertIn("Sipariş giderleri eksik.", excluded)
        self.assertIn("<td>13</td>", excluded)
        self.assertIn("Eksik SKU maliyeti", excluded)

    def test_saved_dates_empty_range_and_bad_dates(self):
        page_html = self.read("?start=2026-12-22&end=2026-12-22")
        self.assertIn('name="start" value="2026-12-22"', page_html)
        self.assertIn("2 sipariş · 1 dahil · 1 özet dışı", page_html)
        self.assertIn("Seçili tarih aralığında sipariş yok.", self.read("orders-table?start=2026-12-30"))
        for query in ("start=2026-12-24&end=2026-12-23", "start=2026-02-30", "start=2026-12-22&start=2026-12-23"):
            with self.subTest(query=query):
                with self.assertRaises(HTTPError) as rejected:
                    self.read(f"orders-table?{query}")
                with closing(rejected.exception) as response:
                    self.assertEqual(response.code, 400)

    def test_comparison_excludes_incomplete_orders_in_each_range(self):
        query = "start=2026-12-22&end=2026-12-22&compare_start=2026-12-23&compare_end=2026-12-23"
        fragment = self.read("orders-table?" + query)
        comparison, _ = fragment.split("<h2>İlk dönem ayrıntıları</h2>")
        for metric, first, second, difference in (
                ("Net satış", "150,50", "130,50", "−20,00"),
                ("Ürün maliyeti", "35,00", "70,00", "+35,00"),
                ("Giderler", "12,00", "15,00", "+3,00"),
                ("Toplam katkı", "103,50", "45,50", "−58,00")):
            self.assertIn(f"<td>TRY</td><td>{metric}</td><td>{first} TRY</td><td>{second} TRY</td>"
                          f"<td>{difference} TRY</td>", comparison)
        self.assertIn("<td>EUR</td><td>Toplam katkı</td><td>—</td><td>70,50 EUR</td><td>—</td>", comparison)
        self.assertIn("<td>2026-12-22 → 2026-12-22</td><td>1</td><td>1</td>", comparison)
        self.assertIn("<td>2026-12-23 → 2026-12-23</td><td>2</td><td>2</td>", comparison)
        _, first_excluded, second_excluded = comparison.split("<details>")
        self.assertIn("<td>15</td>", first_excluded)
        self.assertNotIn("<td>12</td>", first_excluded)
        self.assertIn("<td>12</td>", second_excluded)
        self.assertIn("<td>13</td>", second_excluded)
        page = self.read("?" + query)
        self.assertIn('name="compare_start" value="2026-12-23"', page)
        breakdown = comparison.split('id="sku-contribution-changes"', 1)[1]
        self.assertIn("<td>TRY</td><td>−58,00 TRY</td><td>−58,00 TRY</td><td>0,00 TRY</td>", breakdown)
        self.assertIn("<td>0001</td><td>103,50 TRY</td><td>45,50 TRY</td><td>−58,00 TRY</td>", breakdown)
        self.assertNotIn("UNKNOWN", breakdown)
        self.assertNotIn("<td>EUR</td>", breakdown)

    def test_below_configured_threshold_and_incomplete_sku_alerts(self):
        query = "start=2026-12-22&end=2026-12-22&compare_start=2026-12-23&compare_end=2026-12-23"
        page = self.read("?" + query + "&alert_threshold=58%2C00")
        self.assertIn('name="alert_threshold" inputmode="decimal" maxlength="32" value="58,00"', page)
        alerts = page.split('id="sku-alerts"', 1)[1].split("</div>", 1)[0]
        self.assertIn("Eşik 58,00 TL", alerts)
        self.assertIn("Bu eşikte katkı düşüşü uyarısı yok.", alerts)
        self.assertNotIn("<td>0001</td>", alerts)
        with self.assertRaises(HTTPError) as rejected:
            self.read("orders-table?" + query + "&alert_threshold=0")
        with closing(rejected.exception) as response:
            self.assertEqual(response.code, 400)

    def test_partial_comparison_rejected_and_empty_period_has_no_delta(self):
        for query in ("start=2026-12-22&end=2026-12-22&compare_start=2026-12-23",
                      "start=2026-12-22&compare_start=2026-12-23&compare_end=2026-12-23"):
            with self.assertRaises(HTTPError) as rejected:
                self.read("orders-table?" + query)
            with closing(rejected.exception) as response:
                self.assertEqual(response.code, 400)
        page = self.read("orders-table?start=2026-12-22&end=2026-12-22&compare_start=2026-12-30&compare_end=2026-12-30")
        self.assertIn("<td>TRY</td><td>Toplam katkı</td><td>103,50 TRY</td><td>—</td><td>—</td>", page)
