from bisect import bisect_right
from datetime import date
from dataclasses import dataclass
from pathlib import Path

from .i18n import InputError
from .reader import parse_amount
from .tables import identifier, precision, read_table

Key = tuple[str, str]


class Catalog:
    """Each effective date supersedes the previous version for this SKU and currency."""

    def __init__(self) -> None:
        self.prices: dict[Key, dict[date, int]] = {}
        self.dates: dict[Key, list[date]] = {}

    def __getitem__(self, key: Key) -> int:
        return self.prices[key][date.min]

    def resolve(self, key: Key, day: date, order: str) -> int:
        starts = self.dates.get(key, [])
        index = bisect_right(starts, day)
        if not index:
            raise InputError("unknown", order, *key)
        return self.prices[key][starts[index - 1]]


def load_catalog(path: Path) -> Catalog:
    catalog = Catalog()

    def add(row: dict[str, str]) -> None:
        key = identifier(row["sku"], "sku"), row["currency"]
        start = date.min
        if "valid_from" in row:
            try:
                start = date.fromisoformat(row["valid_from"])
                if start.isoformat() != row["valid_from"]:
                    raise ValueError
            except ValueError:
                raise InputError("cost_date") from None
        prices = catalog.prices.setdefault(key, {})
        if start in prices:
            raise InputError("duplicate_sku", key)
        prices[start] = parse_amount(row["unit_cost"], precision(key[1]), "unit_cost")

    read_table(path, {"sku", "currency", "unit_cost"}, add, optional=frozenset({"valid_from"}))
    catalog.dates = {key: sorted(prices) for key, prices in catalog.prices.items()}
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
    refund_tax: int | None = None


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
        tax = row.get("refund_tax")
        expenses[key] = Expenses(currency, **amounts,
                                 refund_tax=parse_amount(tax, digits, "refund_tax") if tax else None)

    read_table(path, {"order_id", "currency", *fields}, add, optional=frozenset({"refund_tax"}))
    return expenses
