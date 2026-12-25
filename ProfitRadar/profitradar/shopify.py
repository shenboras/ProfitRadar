"""Map consecutive Shopify order lines to validated ProfitRadar orders."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from .i18n import InputError
from .costs import Catalog, Expenses
from .engine import Order
from .products import Item
from .reader import parse_amount
from .tables import identifier, precision, read_table

TOTALS = ("Subtotal", "Shipping", "Refunded Amount")
REQUIRED = {"Name", "Created at", "Currency", "Lineitem sku", "Lineitem quantity", *TOTALS}


@dataclass
class Purchase:
    name: str
    created: date
    currency: str
    subtotal: int
    shipping: int
    refunded: int
    product_cost: int = 0
    items: list[Item] = field(default_factory=list)


def parse_day(value: str) -> date:
    try:
        return datetime.fromisoformat(value).date()
    except ValueError:
        raise InputError("created") from None


def start_purchase(row: dict[str, str]) -> Purchase:
    currency = row["Currency"]
    digits = precision(currency)
    created = parse_day(row["Created at"])
    amounts = [parse_amount(row[key], digits, key) for key in TOTALS]
    return Purchase(row["Name"], created, currency, *amounts)


def load_purchases(path: Path, catalog: Catalog, *, include_items: bool = False) -> list[Purchase]:
    purchases: list[Purchase] = []
    seen: set[str] = set()

    def add(row: dict[str, str]) -> None:
        name = identifier(row["Name"], "Name")
        if name not in seen:
            purchases.append(start_purchase(row))
            seen.add(name)
        else:
            current = purchases[-1]
            if current.name != name or any(row[key] for key in TOTALS):
                raise InputError("repeated", name)
            if row["Currency"] and row["Currency"] != current.currency:
                raise InputError("currency_conflict", name)
            if row["Created at"] and parse_day(row["Created at"]) != current.created:
                raise InputError("date_conflict", name)

        purchase = purchases[-1]
        sku = identifier(row["Lineitem sku"], "Lineitem sku")
        quantity = row["Lineitem quantity"]
        if len(quantity) > 12:
            raise InputError("field_limit", "Lineitem quantity", 12)
        if not re.fullmatch(r"[1-9][0-9]*", quantity):
            raise InputError("quantity", name)
        key = sku, purchase.currency
        if key not in catalog:
            raise InputError("unknown", name, sku, purchase.currency)
        count = int(quantity)
        purchase.product_cost += catalog[key] * count
        if include_items:
            price = parse_amount(row["Lineitem price"], precision(purchase.currency), "Lineitem price")
            purchase.items.append(Item(sku, count, price, catalog[key]))

    required = REQUIRED | {"Lineitem price"} if include_items else REQUIRED
    read_table(path, required, add)
    return purchases


def build_orders(purchases: list[Purchase], expenses: dict[str, Expenses]) -> list[Order]:
    orders = []
    for purchase in purchases:
        name = purchase.name
        if name not in expenses:
            raise InputError("missing_expense", name)
        cost = expenses[name]
        if cost.currency != purchase.currency:
            raise InputError("expense_currency", name)
        if cost.refund > purchase.refunded or cost.refund > purchase.subtotal + purchase.shipping:
            raise InputError("refund_limit", name)
        if purchase.refunded and not cost.refund:
            raise InputError("refund_required", name)
        if cost.recovered_cost > purchase.product_cost:
            raise InputError("recovery", name)
        orders.append(Order(
            name, purchase.created, purchase.currency, purchase.subtotal, purchase.shipping,
            cost.refund, purchase.product_cost - cost.recovered_cost,
            cost.shipping_cost, cost.fees, cost.ads, cost.other_cost,
        ))
    if len(expenses) != len(orders):
        raise InputError("extra")
    return orders
