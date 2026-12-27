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
    taxes: int | None = None
    prices_complete: bool = True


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
    taxes = parse_amount(row["Taxes"], digits, "Taxes") if row.get("Taxes") else None
    if row.get("Discount Amount"):
        parse_amount(row["Discount Amount"], digits, "Discount Amount")
    if row.get("sales_basis", "net_ex_tax") != "net_ex_tax":
        raise InputError("sales_basis")
    return Purchase(row["Name"], created, currency, *amounts, taxes=taxes)


def load_purchases(path: Path, catalog: Catalog, *, include_items: bool = False,
                   optional_price: bool = False) -> list[Purchase]:
    purchases: list[Purchase] = []
    seen: set[str] = set()
    lines: set[tuple[str, ...]] = set()

    def add(row: dict[str, str]) -> None:
        name = identifier(row["Name"], "Name")
        if name not in seen:
            purchases.append(start_purchase(row))
            seen.add(name)
            lines.clear()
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
        if row.get("sales_basis") and row["sales_basis"] != "net_ex_tax":
            raise InputError("sales_basis")
        if "Lineitem id" in row:
            identity = (identifier(row["Lineitem id"], "Lineitem id"),)
        else:
            identity = (sku, quantity)
        if identity in lines:
            raise InputError("duplicate_line", name)
        lines.add(identity)
        key = sku, purchase.currency
        unit_cost = catalog.resolve(key, purchase.created, name)
        count = int(quantity)
        purchase.product_cost += unit_cost * count
        if include_items or optional_price:
            try:
                price = parse_amount(row.get("Lineitem price", ""), precision(purchase.currency),
                                     "Lineitem price")
            except InputError:
                if include_items:
                    raise
                purchase.prices_complete = False
            else:
                purchase.items.append(Item(sku, count, price, unit_cost))

    required = REQUIRED | {"Lineitem price"} if include_items else REQUIRED
    read_table(path, required, add, optional=frozenset({
        "Lineitem price", "Lineitem id", "Taxes", "Discount Amount", "sales_basis",
    }))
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
        gap = purchase.refunded - cost.refund
        # Only a full reversal with exact source tax can explain an implicit gap.
        tax = cost.refund_tax
        if tax is None:
            full = cost.refund == purchase.subtotal + purchase.shipping
            tax = purchase.taxes if gap and full else 0
        if gap != tax or (purchase.taxes is not None and gap > purchase.taxes):
            raise InputError("refund_gap", name)
        if cost.recovered_cost and not cost.refund:
            raise InputError("no_return", name)
        if cost.recovered_cost > purchase.product_cost:
            raise InputError("recovery", name)
        orders.append(Order(
            name, purchase.created, purchase.currency, purchase.subtotal, purchase.shipping,
            cost.refund, purchase.product_cost - cost.recovered_cost,
            cost.shipping_cost, cost.fees, cost.ads, cost.other_cost, cost.recovered_cost,
        ))
    if len(expenses) != len(orders):
        raise InputError("extra")
    return orders
