"""Validate a v1 JSON finance batch and adapt it to the existing engine."""
import re
from collections import defaultdict
from datetime import date

from .costs import Expenses
from .engine import Order, Report, summarize
from .reader import PRECISION
from .shopify import Purchase, build_orders


class ContractError(ValueError):
    """An incomplete or invalid batch."""


def required(record: object, fields: str, path: str) -> dict:
    if not isinstance(record, dict):
        raise ContractError(f"{path}: expected object")
    for field in fields.split():
        if field not in record:
            raise ContractError(f"{path}.{field}: missing")
    return record


def identifier(value: object, path: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip() or not value.isprintable() or len(value) > 256:
        raise ContractError(f"{path}: invalid identifier")
    return value


def day(value: object, path: str) -> date:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ContractError(f"{path}: expected calendar date")


def money(value: object, currency: str, path: str) -> int:
    record = required(value, "currency minor_units", path)
    units = record["minor_units"]
    if record["currency"] != currency:
        raise ContractError(f"{path}.currency: expected {currency}")
    if not isinstance(units, str) or not re.fullmatch(r"0|[1-9][0-9]{0,31}", units):
        raise ContractError(f"{path}.minor_units: expected nonnegative integer string")
    return int(units)


def currency_of(record: dict, path: str) -> str:
    currency = record["currency"]
    if not isinstance(currency, str) or currency not in PRECISION:
        raise ContractError(f"{path}.currency: unsupported currency")
    return currency


def records(value: object, path: str) -> list:
    if not isinstance(value, list) or not value:
        raise ContractError(f"{path}: expected nonempty array")
    return value


def cost_index(rows: object) -> dict:
    index = defaultdict(list)
    for i, value in enumerate(records(rows, "cost_versions")):
        path = f"cost_versions[{i}]"
        row = required(value, "variant_id currency valid_from valid_to unit_cost", path)
        currency = currency_of(row, path)
        key = identifier(row["variant_id"], f"{path}.variant_id"), currency
        start = day(row["valid_from"], f"{path}.valid_from")
        end = day(row["valid_to"], f"{path}.valid_to") if row["valid_to"] is not None else None
        if end is not None and end <= start:
            raise ContractError(f"{path}: invalid validity interval")
        index[key].append((start, end, money(row["unit_cost"], currency, f"{path}.unit_cost")))
    for key, versions in index.items():
        versions.sort(key=lambda version: version[0])
        for (_, end, _), (start, _, _) in zip(versions, versions[1:]):
            if end is None or start < end:
                raise ContractError(f"cost_versions: overlapping intervals for {key}")
    return index


def effective_unit_cost(index, key, created):
    for start, end, unit_cost in index.get(key, ()):
        if start <= created and (end is None or created < end):
            return unit_cost
    return None


def calculate_batch(payload: object) -> list[Report]:
    """Calculate a single, already scoped store batch. No storage or side effects."""
    return summarize(batch_orders(payload))


def batch_orders(payload: object) -> list[Order]:
    """Validate a finance batch and expose the orders shared by report views."""
    batch = required(payload, "schema_version tenant_id store_id batch_id orders cost_versions", "batch")
    if type(batch["schema_version"]) is not int or batch["schema_version"] != 1:
        raise ContractError("batch.schema_version: unsupported version")
    for key in ("tenant_id", "store_id", "batch_id"):
        identifier(batch[key], f"batch.{key}")

    index = cost_index(batch["cost_versions"])
    purchases = []
    expenses = {}
    fields = "shipping_cost fees ads other_cost refund recovered_cost refund_tax"
    for i, value in enumerate(records(batch["orders"], "orders")):
        path = f"orders[{i}]"
        row = required(value, "external_id store_business_date currency tax_basis sales shipping_income refunded_gross taxes lines expenses", path)
        key = identifier(row["external_id"], f"{path}.external_id")
        if key in expenses:
            raise ContractError(f"{path}.external_id: duplicate order")
        created = day(row["store_business_date"], f"{path}.store_business_date")
        currency = currency_of(row, path)
        if row["tax_basis"] != "net_ex_tax":
            raise ContractError(f"{path}.tax_basis: expected net_ex_tax")

        def amount(field: str) -> int:
            return money(row[field], currency, f"{path}.{field}")

        purchase = Purchase(key, created, currency, amount("sales"), amount("shipping_income"),
                            amount("refunded_gross"), taxes=amount("taxes"))
        seen = set()
        for j, item in enumerate(records(row["lines"], f"{path}.lines")):
            line_path = f"{path}.lines[{j}]"
            line = required(item, "external_id variant_id quantity", line_path)
            line_id = identifier(line["external_id"], f"{line_path}.external_id")
            variant = identifier(line["variant_id"], f"{line_path}.variant_id")
            quantity = line["quantity"]
            if type(quantity) is not int or not 1 <= quantity <= 999_999_999_999:
                raise ContractError(f"{line_path}.quantity: expected positive integer")
            if line_id in seen:
                raise ContractError(f"{line_path}.external_id: duplicate line")
            seen.add(line_id)
            unit_cost = effective_unit_cost(index, (variant, currency), created)
            if unit_cost is None:
                raise ContractError(f"{line_path}: no effective cost")
            purchase.product_cost += quantity * unit_cost

        costs = required(row["expenses"], fields, f"{path}.expenses")
        expenses[key] = Expenses(currency, **{
            field: money(costs[field], currency, f"{path}.expenses.{field}")
            for field in fields.split()
        })
        purchases.append(purchase)
    return build_orders(purchases, expenses)
