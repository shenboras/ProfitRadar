"""Allocate validated order totals to SKUs in whole minor currency units."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

from .engine import Order


@dataclass(frozen=True)
class Item:
    sku: str
    quantity: int
    unit_price: int | None
    unit_cost: int


@dataclass
class Product:
    sku: str
    currency: str
    quantity: int = 0
    net_sales: int = 0
    expenses: int = 0
    product_cost: int = 0

    @property
    def contribution(self) -> int:
        return self.net_sales - self.expenses

    @property
    def shared_expenses(self) -> int:
        return self.expenses - self.product_cost

    @property
    def percentage(self) -> Fraction | None:
        if not self.net_sales:
            return None
        return Fraction(100 * self.contribution, self.net_sales)


def allocate(total: int, weights: dict[str, int]) -> dict[str, int]:
    """Assign indivisible units by largest remainder, breaking ties by SKU."""
    denominator = sum(weights.values())
    if not denominator:
        if total:
            raise ValueError("Cannot allocate a nonzero amount without weights")
        return dict.fromkeys(weights, 0)
    shares = {}
    remainders = {}
    for sku, weight in weights.items():
        shares[sku], remainders[sku] = divmod(total * weight, denominator)
    remaining = total - sum(shares.values())
    ranked = sorted(weights, key=lambda sku: (-remainders[sku], sku))
    for sku in ranked[:remaining]:
        shares[sku] += 1
    return shares


def split_order(order: Order, items: Sequence[Item]) -> list[Product]:
    quantities: dict[str, int] = {}
    prices: dict[str, int] = {}
    costs: dict[str, int] = {}
    for item in items:
        sku = item.sku
        quantities[sku] = quantities.get(sku, 0) + item.quantity
        if item.unit_price is not None:
            prices[sku] = prices.get(sku, 0) + item.quantity * item.unit_price
        costs[sku] = costs.get(sku, 0) + item.quantity * item.unit_cost

    weights = prices if all(item.unit_price is not None for item in items) and any(prices.values()) else quantities
    sales = allocate(order.net_sales, weights)
    shared = allocate(order.expenses - order.product_cost, weights)
    recovered = allocate(sum(costs.values()) - order.product_cost, costs)
    return [
        Product(sku, order.currency, quantity, sales[sku],
                costs[sku] - recovered[sku] + shared[sku], costs[sku] - recovered[sku])
        for sku, quantity in quantities.items()
    ]


def summarize_products(orders: list[Order], items: Mapping[str, Sequence[Item]]) -> dict[str, list[Product]]:
    groups: dict[str, dict[str, Product]] = {}
    for order in orders:
        group = groups.setdefault(order.currency, {})
        for row in split_order(order, items[order.order_id]):
            if row.sku not in group:
                group[row.sku] = Product(row.sku, order.currency)
            product = group[row.sku]
            product.quantity += row.quantity
            product.net_sales += row.net_sales
            product.expenses += row.expenses
            product.product_cost += row.product_cost
    return {
        currency: sorted(group.values(), key=lambda p: (-p.contribution, p.sku))
        for currency, group in groups.items()
    }


@dataclass(frozen=True)
class ContributionEffects:
    quantity: int
    net_sales_per_unit: int
    product_cost: int
    shared_expenses: int


def contribution_effects(before: Product, after: Product) -> ContributionEffects:
    """Change quantity first, then unit revenue, unit product cost and unit shared expenses."""
    if not before.quantity or not after.quantity:
        return ContributionEffects(after.contribution - before.contribution, 0, 0, 0)

    factor = Fraction(after.quantity, before.quantity)
    volume_step = round(before.contribution * factor)
    sales_step = round(after.net_sales - before.expenses * factor)
    cost_step = round(after.net_sales - after.product_cost - before.shared_expenses * factor)
    return ContributionEffects(
        volume_step - before.contribution, sales_step - volume_step,
        cost_step - sales_step, after.contribution - cost_step,
    )
