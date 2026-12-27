"""Read one real Shopify test order and check the local contribution calculation."""

from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from .costs import Expenses
from .revision_view import _money
from .shopify_order_contribution import business_day, order_contributions, order_expense_block
from .shopify_order_sync import PILOT_SCOPE, ShopifyOrderSync

_TEST_UNIT_COST = 4000
_TEST_EXPENSES = Expenses("TRY", shipping_cost=1000, fees=500, ads=1000, other_cost=0, refund=0, recovered_cost=0)


class SelectedOrder:
    """Present only the chosen test order to the normal import service."""

    def __init__(self, adapter, order_id):
        self.adapter = adapter
        self.shop = adapter.shop
        self.order_id = order_id

    def snapshots(self):
        for order in self.adapter.snapshots():
            if order["external_id"] == self.order_id:
                yield order
                return
        raise ValueError("Seçilen Shopify test siparişi tekrar okunamadı.")


def _eligible_order(order):
    return (order["totals"]["current_total"]["currency"] == "TRY"
            and not order_expense_block(order)
            and all(line["sku"] or line["variant_id"] for line in order["lines"]))


def verify_one_test_order(adapter, *, timezone="Europe/Istanbul"):
    sample = next((order for order in adapter.snapshots() if _eligible_order(order)), None)
    if sample is None:
        raise ValueError("Ödenmiş, iadesiz ve SKU veya varyant bilgisi olan bir TRY test siparişi bulunamadı.")
    order_id = sample["external_id"]
    selected = SelectedOrder(adapter, order_id)

    with TemporaryDirectory(prefix="profitradar-live-order-") as folder:
        database = Path(folder) / "acceptance.sqlite"
        service = ShopifyOrderSync(database)
        service.grant(*PILOT_SCOPE)
        first = service.sync(*PILOT_SCOPE, selected)
        second = service.sync(*PILOT_SCOPE, selected)
        imported = service.orders(*PILOT_SCOPE, adapter.shop)
        if (first != dict(created=1, updated=0, unchanged=0)
                or second != dict(created=0, updated=0, unchanged=1)
                or len(imported) != 1):
            raise ValueError("İlk aktarımda 1 yeni, tekrarda 0 yeni sabit sipariş doğrulanamadı.")

    order, = imported
    if not _eligible_order(order):
        raise ValueError("Test siparişi aktarım sırasında değişti.")
    skus = {line["sku"] or line["variant_id"] for line in order["lines"]}
    day = business_day(order, ZoneInfo(timezone)).isoformat()
    costs = [dict(variant_id=sku, currency="TRY", valid_from=day, valid_to=None,
                  unit_cost=dict(currency="TRY", minor_units=str(_TEST_UNIT_COST))) for sku in sorted(skus)]
    actual, = order_contributions(
        [order], cost_versions=costs, timezone=timezone, manual_expenses={order_id: _TEST_EXPENSES},
    )
    totals = order["totals"]
    net_sales = int(totals["current_total"]["minor_units"]) - int(totals["current_tax"]["minor_units"])
    quantity = sum(line["quantity"] for line in order["lines"])
    product_cost = quantity * _TEST_UNIT_COST
    operating_expenses = _TEST_EXPENSES.shipping_cost + _TEST_EXPENSES.fees + _TEST_EXPENSES.ads
    expected = net_sales - product_cost - operating_expenses
    if (actual.calculated_order is None or actual.calculated_order.net_sales != net_sales
            or actual.product_cost != product_cost or actual.amount != expected):
        raise ValueError(actual.warning or "ProfitRadar katkısı bağımsız kontrol hesabıyla uyuşmadı.")
    return (order_id, first["created"], second["created"], quantity, net_sales,
            product_cost, operating_expenses, expected, actual.amount)


def print_acceptance(adapter):
    order, first, repeat, quantity, sales, costs, expenses, expected, actual = verify_one_test_order(adapter)
    def display(amount):
        return _money(amount, "TRY").replace(" TRY", " TL")

    print(f"Shopify test siparişi: {order.rsplit('/', 1)[-1]}")
    print(f"İlk aktarım: {first} yeni sipariş. Tekrar: {repeat} yeni sipariş.")
    print(f"Vergi hariç net satış: {display(sales)}")
    print(f"Sentetik ürün maliyeti: {quantity} adet × {display(_TEST_UNIT_COST)} = {display(costs)}")
    print(f"Sentetik giderler: {display(expenses)}")
    print(f"Beklenen katkı: {display(expected)}. ProfitRadar katkısı: {display(actual)}.")
    print("CANLI SHOPIFY SİPARİŞ VE KATKI TESTİ BAŞARILI.")
