from dataclasses import dataclass
from pathlib import Path

from .i18n import InputError
from .reader import parse_amount
from .tables import identifier, precision, read_table

Catalog = dict[tuple[str, str], int]


def load_catalog(path: Path) -> Catalog:
    catalog: Catalog = {}

    def add(row: dict[str, str]) -> None:
        key = identifier(row["sku"], "sku"), row["currency"]
        if key in catalog:
            raise InputError("duplicate_sku", key)
        catalog[key] = parse_amount(row["unit_cost"], precision(key[1]), "unit_cost")

    read_table(path, {"sku", "currency", "unit_cost"}, add)
    return catalog


@dataclass(frozen=True)
class Expenses:
    currency: str
    shipping_cost: int
    fees: int
    ads: int
    other_cost: int
    refund: int
    recovered_cost: int


def load_expenses(path: Path) -> dict[str, Expenses]:
    expenses: dict[str, Expenses] = {}
    fields = ("shipping_cost", "fees", "ads", "other_cost", "refund", "recovered_cost")

    def add(row: dict[str, str]) -> None:
        key = identifier(row["order_id"], "order_id")
        if key in expenses:
            raise InputError("duplicate_cost", key)
        currency = row["currency"]
        digits = precision(currency)
        amounts = {name: parse_amount(row[name], digits, name) for name in fields}
        expenses[key] = Expenses(currency, **amounts)

    read_table(path, {"order_id", "currency", *fields}, add)
    return expenses
