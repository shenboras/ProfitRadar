"""Local acceptance scenario for the Shopify profitability pilot."""

from contextlib import contextmanager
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
from profitradar.shopify_order_sync import ShopifyOrders, ShopifyOrderSync
from profitradar.shopify_sku_alert_history import ShopifySkuAlertHistory
from profitradar.shopify_pilot_backup import PilotFiles, create_backup, restore_backup
from .test_shopify_order_sync import SHOP, SCOPE, TestTransport, page, sample

_QUERY = "start=2026-12-22&end=2026-12-22&compare_start=2026-12-23&compare_end=2026-12-23&alert_threshold=25"
_ALERT_KEY = ["0001", "2026-12-22", "2026-12-22", "2026-12-23", "2026-12-23"]


@contextmanager
def pilot_view(files, *, read_only=False):
    server, url = create_server(
        files.database, *SCOPE, None, order_source=(files.database, SHOP),
        order_costs=files.costs, order_expenses=files.expenses,
        enable_order_costs=True, enable_alert_history=True, read_only_orders=read_only,
    )
    with server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        try:
            yield url
        finally:
            server.shutdown()
            worker.join()


def request_view(url, route="", *, payload=None, evaluate=False):
    headers = {}
    body = None
    if payload is not None or evaluate:
        headers["Origin"] = f"http://{urlsplit(url).netloc}"
        body = json.dumps(payload).encode() if payload is not None else b""
        if payload is not None:
            headers["Content-Type"] = "application/json"
    request = Request(url + route, data=body, headers=headers)
    with urlopen(request, timeout=4) as response:
        return response.read().decode()


class ShopifyPilotAcceptanceTests(TestCase):
    def test_orders_to_resolved_alert_and_backup_restore(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            files = PilotFiles.in_directory(directory)
            database = files.database
            files.costs.write_text("sku,currency,unit_cost,valid_from\n0001,TRY,70.00,2026-12-24\n")
            files.expenses.write_text(
                "order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost\n"
                "gid://shopify/Order/10,TRY,0,0,0,0,0,0\n"
            )

            # The production adapter sees realistic, read-only GraphQL responses.
            transport = TestTransport()
            prior, current = sample(10), sample(11)
            current.update(createdAt="2026-12-23T12:00:00Z", updatedAt="2026-12-23T13:00:00Z")
            transport.pages = {None: page([prior], "next"), "next": page([current])}

            sync = ShopifyOrderSync(database)
            sync.grant(*SCOPE)
            adapter = ShopifyOrders(SHOP, "local-test-token", opener=transport)
            self.assertEqual(sync.sync(*SCOPE, adapter), dict(created=2, updated=0, unchanged=0))
            self.assertEqual(sync.sync(*SCOPE, adapter), dict(created=0, updated=0, unchanged=2))
            ShopifyManualCosts(database).grant_cost_approval(*SCOPE)

            with pilot_view(files) as url:
                pending = request_view(url, f"orders-table?{_QUERY}", evaluate=True)
                self.assertIn("Eksik SKU maliyeti", pending)
                self.assertIn("Henüz çözülen SKU uyarısı yok.", pending)
                self.assertEqual(ShopifySkuAlertHistory(database).activity(*SCOPE, SHOP)[0], [])

                saved = request_view(url, "order-cost", payload=dict(
                    order_gid="gid://shopify/Order/10", line_gid="gid://shopify/LineItem/3",
                    unit_cost="40,00", valid_from="2026-12-22",
                ))
                self.assertEqual(json.loads(saved), {"created": True})
                expenses_missing = request_view(url, f"orders-table?{_QUERY}", evaluate=True)
                self.assertIn("Sipariş giderleri eksik.", expenses_missing)
                self.assertIn("Açık SKU uyarısı yok.", expenses_missing)

                result = request_view(url, "order-expenses", payload=dict(
                    order_gid="gid://shopify/Order/11", shipping_cost="10", fees="5", ads="10", other_cost="0",
                ))
                self.assertEqual(json.loads(result), {"created": True})

                calculated = request_view(url, f"orders-table?{_QUERY}", evaluate=True)
                self.assertIn("<td>Toplam katkı</td><td>50,50 TRY</td><td>25,50 TRY</td><td>−25,00 TRY</td>", calculated)
                self.assertIn("<td>TRY</td><td>−25,00 TRY</td><td>−25,00 TRY</td><td>0,00 TRY</td>", calculated)
                first, = ShopifySkuAlertHistory(database).activity(*SCOPE, SHOP)[0]
                self.assertEqual((first["sku"], first["reason"], first["impact"]), ("0001", "Giderler", "-2500"))
                self.assertEqual(json.loads(request_view(url, "alert-status", payload=dict(
                    key=_ALERT_KEY, action="resolve",
                ))), {"saved": True})
                replayed = request_view(url, f"orders-table?{_QUERY}", evaluate=True)
                self.assertIn("Açık SKU uyarısı yok.", replayed)
                self.assertIn("<td>Çözüldü</td>", replayed)

            backup = create_backup(files, directory / "backups", timezone="UTC")
            copy, timezone = restore_backup(backup, directory / "restores")
            self.assertEqual(timezone, "UTC")
            self.assertNotEqual(copy.database, files.database)
            self.assertEqual(copy.costs.read_bytes(), files.costs.read_bytes())
            self.assertEqual(copy.expenses.read_bytes(), files.expenses.read_bytes())
            self.assertEqual(ShopifyOrderSync(copy.database).orders(*SCOPE, SHOP), sync.orders(*SCOPE, SHOP))

            with pilot_view(copy, read_only=True) as url:
                self.assertIn("Yedekten açılan kopya · Salt okunur", request_view(url))
                restored = request_view(url, f"orders-table?{_QUERY}")
                self.assertEqual(restored, replayed)
                with self.assertRaises(HTTPError) as rejected:
                    request_view(url, f"orders-table?{_QUERY}", evaluate=True)
                with rejected.exception as error:
                    self.assertEqual(error.code, 404)
                self.assertIn("<td>Toplam katkı</td><td>50,50 TRY</td><td>25,50 TRY</td><td>−25,00 TRY</td>", restored)
                self.assertIn("Açık SKU uyarısı yok.", restored)
                self.assertIn("<td>Çözüldü</td>", restored)
                active, resolved, _ = ShopifySkuAlertHistory(copy.database).activity(*SCOPE, SHOP)
                self.assertEqual(active, [])
                self.assertEqual(len(resolved), 1)
                self.assertEqual(resolved[0]["recorded_at"], first["recorded_at"])

    def test_damaged_backup_is_rejected_without_a_partial_restore(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            files = PilotFiles.in_directory(directory)
            sync = ShopifyOrderSync(files.database)
            sync.grant(*SCOPE)
            backup = create_backup(files, directory / "backups", timezone="UTC")
            restored, _ = restore_backup(backup, directory / "restores")
            self.assertFalse(restored.costs.exists())
            self.assertFalse(restored.expenses.exists())
            with (backup / files.database.name).open("ab") as stream:
                stream.write(b"corrupted")
            failed_root = directory / "failed-restores"
            with self.assertRaisesRegex(ValueError, "bütünlük kontrolünden geçmedi"):
                restore_backup(backup, failed_root)
            self.assertEqual(list(failed_root.iterdir()), [])
