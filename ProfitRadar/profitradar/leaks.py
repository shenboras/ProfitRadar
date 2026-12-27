"""Single-currency contribution diagnostics. All money is in minor units."""
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction

from .engine import Order
from .products import Item

FACTORS = ("refund", "product_cost", "ads", "shipping_cost", "fees", "other_cost")


def loss_rows(orders: list[Order]) -> list[dict]:
    rows = []
    for order in orders:
        if order.contribution >= 0:
            continue
        amounts = {field: getattr(order, field) for field in FACTORS if getattr(order, field)}
        ranked = sorted(amounts, key=amounts.get, reverse=True)
        rows.append(dict(id=order.order_id, day=order.date.isoformat(), loss=-order.contribution,
                         revenue=order.sales + order.shipping_income, factors=amounts,
                         largest=ranked[0], decisive=[k for k in ranked if amounts[k] >= -order.contribution]))
    return sorted(rows, key=lambda row: (-row["loss"], row["id"]))


def margin(orders: list[Order]) -> Fraction | None:
    sales = sum(o.net_sales for o in orders)
    return Fraction(sum(o.contribution for o in orders), sales) if sales else None


def unit_costs(orders: list[Order], items: dict[str, list[Item]]) -> dict[str, tuple[int, int]]:
    values = defaultdict(int)
    counts = defaultdict(int)
    for order in orders:
        for item in items[order.order_id]:
            values[item.sku] += item.unit_cost * item.quantity
            counts[item.sku] += item.quantity
    return {sku: (values[sku], count) for sku, count in counts.items()}


def cost_changes(current: list[Order], previous: list[Order],
                 items: dict[str, list[Item]]) -> list[dict]:
    """Compare gross catalog cost at today's volume, independent of stock recovery."""
    before = unit_costs(previous, items)
    changes = []
    for sku, (value, count) in unit_costs(current, items).items():
        if sku not in before:
            continue
        old_value, old_count = before[sku]
        old = Fraction(old_value, old_count)
        difference = value - old * count
        if difference:
            changes.append(dict(sku=sku, units=count, old=round(old),
                                current=round(Fraction(value, count)), impact=round(difference)))
    return sorted(changes, key=lambda row: (-row["impact"], row["sku"]))


def detect(orders: list[Order], days: int, items: dict[str, list[Item]] | None = None) -> dict:
    if not orders or len({o.currency for o in orders}) != 1 or days not in (7, 30, 90):
        raise ValueError("Invalid comparison scope")
    if len({o.order_id for o in orders}) != len(orders):
        raise ValueError("Duplicate order")
    end = max(o.date for o in orders)
    start = end - timedelta(days=days - 1)
    previous_start = date.fromordinal(max(1, start.toordinal() - days))
    current = [o for o in orders if o.date >= start]
    previous = [o for o in orders if previous_start <= o.date < start]
    losses = loss_rows(current)
    result = dict(start=start.isoformat(), end=end.isoformat(), losses=losses,
                  total=sum(row["loss"] for row in losses), comparison=None, costs=None)
    if not previous or min(o.date for o in orders) > previous_start or start.toordinal() <= days:
        return result
    prior, now = margin(previous), margin(current)
    change = None if prior is None or now is None else round((now - prior) * 10000)
    result["comparison"] = dict(start=previous_start.isoformat(),
                                end=(start - timedelta(days=1)).isoformat(),
                                loss=sum(max(0, -o.contribution) for o in previous),
                                count=len(previous), marginChange=change,
                                marginDropped=change is not None and now < prior)
    if items is not None:
        result["costs"] = cost_changes(current, previous, items)
    return result
