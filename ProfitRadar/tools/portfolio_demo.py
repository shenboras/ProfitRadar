"""Open the local ProfitRadar portfolio demo with synthetic Shopify orders."""

from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
import webbrowser

from profitradar.live_revision_view import create_server
from profitradar.shopify_order_csv import CSV_SCOPE, CSV_SHOP, ShopifyCsvOrders
from profitradar.shopify_order_sync import ShopifyOrderSync
from profitradar.shopify_pilot_backup import PilotFiles
from profitradar.shopify_pilot_workspace import prepare_pilot


def main():
    fixture = Path(__file__).resolve().parents[1] / "tests/fixtures/shopify_seller_orders_anonymous.csv"
    with TemporaryDirectory(prefix="profitradar-demo-") as directory:
        files = PilotFiles.in_directory(Path(directory))
        prepare_pilot(files, scope=CSV_SCOPE)
        ShopifyOrderSync(files.database).sync(*CSV_SCOPE, ShopifyCsvOrders(fixture.read_bytes()))
        files.costs.write_text("sku,currency,unit_cost,valid_from\nMUG,TRY,40.00,2026-12-22\n",
                               encoding="utf-8")
        files.expenses.write_text(
            "order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost\n"
            "#201,TRY,10,5,15,0,0,0\n#202,TRY,10,5,15,0,0,0\n",
            encoding="utf-8",
        )
        periods = urlencode(dict(start="2026-12-22", end="2026-12-22",
                                 compare_start="2026-12-23", compare_end="2026-12-23",
                                 alert_threshold="100"))
        server, url = create_server(
            files.database, *CSV_SCOPE, None, order_source=(files.database, CSV_SHOP),
            order_costs=files.costs, order_expenses=files.expenses, order_timezone="Europe/Istanbul",
            enable_order_costs=True, enable_alert_history=True, enable_order_csv=True,
        )
        with server:
            demo_url = f"{url}?{periods}"
            print(demo_url, flush=True)
            print("ProfitRadar portföy demosu. Kapatmak için Control+C.", flush=True)
            webbrowser.open(demo_url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
