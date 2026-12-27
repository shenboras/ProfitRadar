"""Calculate contribution from complete, reconciled Shopify test order inputs."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .contracts import cost_index, effective_unit_cost, money
from .costs import load_catalog, load_expenses
from .engine import Order
from .products import Item, summarize_products


@dataclass(frozen=True)
class Contribution:
    product_cost: int | None = None
    amount: int | None = None
    warning: str = ""
    missing: tuple = ()
    missing_expenses: bool = False
    calculated_order: Order | None = None
    items: tuple[Item, ...] = ()


def _csv_cost_index(path):
    catalog = load_catalog(path)
    return {
        key: [(start, end, catalog.prices[key][start])
              for start, end in zip(dates, [*dates[1:], None], strict=True)]
        for key, dates in catalog.dates.items()
    }


def catalog_index(costs_path, cost_versions):
    if costs_path and Path(costs_path).is_file():
        return _csv_cost_index(Path(costs_path))
    return cost_index(list(cost_versions)) if cost_versions else {}


def with_manual_costs(base, manual_costs):
    index = {key: intervals.copy() for key, intervals in base.items()}
    for key, versions in manual_costs.items():
        authoritative = base.get(key, ())
        starts = [start for start, _, _ in authoritative]
        for (start, cents), next_version in zip(versions, [*versions[1:], None], strict=True):
            if effective_unit_cost(base, key, start) is not None:
                continue
            next_authoritative = next((boundary for boundary in starts if boundary > start), None)
            ends = [end for end in (next_authoritative, next_version[0] if next_version else None) if end is not None]
            index.setdefault(key, []).append((start, min(ends) if ends else None, cents))
    return index


def cost_key(index, line, currency):
    variant, sku = line["variant_id"], line["sku"]
    if (variant, currency) in index:
        return variant, currency
    return sku or variant, currency


def business_day(order, zone):
    return datetime.fromisoformat(order["created_at"]).astimezone(zone).date()


def expense_catalog(path):
    return load_expenses(Path(path)) if path and Path(path).is_file() else {}


def order_contributions(orders, *, costs_path=None, expenses_path=None, cost_versions=(), timezone="UTC",
                        manual_costs=None, manual_expenses=None):
    index = with_manual_costs(catalog_index(costs_path, cost_versions), manual_costs or {})
    expenses = (manual_expenses or {}) | expense_catalog(expenses_path)
    zone = ZoneInfo(timezone)
    return [_contribution(order, index, expenses, zone) for order in orders]


def summarize_order_skus(contributions):
    complete = [(row.calculated_order, row.items) for row in contributions if row.calculated_order is not None]
    grouped = summarize_products([order for order, _ in complete], {order.order_id: items for order, items in complete})
    return {currency: {product.sku: product for product in products}
            for currency, products in grouped.items()}


def order_expense_block(order):
    if order["cancelled_at"] or order["financial_status"] != "PAID":
        return "Ödenmiş ve iptal edilmemiş sipariş gerekli."
    lines = order["lines"]
    if not lines or any(line["current_quantity"] != line["quantity"] or line["quantity"] <= 0 for line in lines):
        return "Sipariş kalemlerini ve iadeleri mutabakat için kontrol edin."
    totals = order["totals"]
    if money(totals["refunded"], totals["current_total"]["currency"], "refunded"):
        return "İade için mutabakat gerekli."
    return ""


def _contribution(order, index, expenses, zone):
    blocked = order_expense_block(order)
    if blocked:
        return Contribution(warning=blocked)
    totals = order["totals"]
    currency = totals["current_total"]["currency"]
    expense = expenses.get(order["external_id"])
    created = business_day(order, zone)
    product_cost = 0
    items = []
    missing = {}
    unavailable = set()
    for line in order["lines"]:
        key = cost_key(index, line, currency)
        unit = effective_unit_cost(index, key, created)
        if unit is not None:
            quantity = line["quantity"]
            product_cost += unit * quantity
            # The Shopify snapshot carries order totals and quantities, without line revenue.
            items.append(Item(line["sku"] or line["variant_id"], quantity, None, unit))
        elif key[0]:
            missing.setdefault(key[0], line["external_id"])
            unavailable.add(key[0])
        else:
            unavailable.add(line["external_id"])
    if unavailable:
        warning = f"Eksik SKU maliyeti ({created.isoformat()}): " + ", ".join(sorted(unavailable))
        return Contribution(warning=warning, missing=tuple(
            (sku, line_id, created.isoformat()) for sku, line_id in sorted(missing.items())
        ), missing_expenses=expense is None)

    gross = money(totals["current_total"], currency, "current_total")
    tax = money(totals["current_tax"], currency, "current_tax")
    subtotal = money(totals["original_subtotal"], currency, "original_subtotal")
    shipping = money(totals["original_shipping"], currency, "original_shipping")
    expected = subtotal + shipping + (0 if order["taxes_included"] else tax)
    if gross != expected or gross < tax:
        return Contribution(product_cost, warning="Shopify toplamı vergi ve kargoyla mutabakat gerektiriyor.")
    if expense is None:
        return Contribution(product_cost, warning="Sipariş giderleri eksik.", missing_expenses=True)
    if expense.currency != currency or expense.refund or expense.recovered_cost or expense.refund_tax:
        return Contribution(product_cost, warning="Giderlerin para birimi veya iade bilgisi uyuşmuyor.")

    # Net order revenue already includes eligible shipping income and discounts.
    result = Order(order["external_id"], created, currency, gross - tax, 0, 0, product_cost,
                   expense.shipping_cost, expense.fees, expense.ads, expense.other_cost)
    return Contribution(product_cost, result.contribution, calculated_order=result, items=tuple(items))
