"""All monetary values are integers in the currency's smallest unit."""

from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from collections.abc import Iterable


@dataclass(frozen=True, slots=True)
class Order:
    order_id: str
    date: date
    currency: str
    sales: int
    shipping_income: int
    refund: int
    product_cost: int
    shipping_cost: int
    fees: int
    ads: int
    other_cost: int
    recovered_cost: int = 0  # Already deducted from product_cost.

    @property
    def net_sales(self) -> int:
        return self.sales + self.shipping_income - self.refund

    @property
    def expenses(self) -> int:
        return self.product_cost + self.shipping_cost + self.fees + self.ads + self.other_cost

    @property
    def contribution(self) -> int:
        return self.net_sales - self.expenses


@dataclass(frozen=True, slots=True)
class Report:
    currency: str
    count: int
    net_sales: int
    expenses: int
    losses: dict[str, int]
    break_even: tuple[str, ...]

    @property
    def contribution(self) -> int:
        return self.net_sales - self.expenses

    @property
    def percentage(self) -> Fraction | None:
        if self.net_sales == 0:
            return None
        return Fraction(self.contribution * 100, self.net_sales)


@dataclass(slots=True)
class _Totals:
    count: int = 0
    sales: int = 0
    expenses: int = 0
    losses: dict[str, int] = field(default_factory=dict)
    even: list[str] = field(default_factory=list)


def summarize(orders: Iterable[Order]) -> list[Report]:
    """Accumulate once per order without retaining a second list of orders."""
    groups: dict[str, _Totals] = {}
    for order in orders:
        totals = groups.get(order.currency)
        if totals is None:
            totals = groups[order.currency] = _Totals()
        sales, expenses = order.net_sales, order.expenses
        totals.count += 1
        totals.sales += sales
        totals.expenses += expenses
        if sales < expenses:
            totals.losses[order.order_id] = sales - expenses
        elif sales == expenses:
            totals.even.append(order.order_id)

    return [
        Report(code, t.count, t.sales, t.expenses, t.losses, tuple(t.even))
        for code, t in sorted(groups.items())
    ]
