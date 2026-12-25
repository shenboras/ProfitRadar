"""Order-level advertising analysis in minor currency units."""

from dataclasses import dataclass
from fractions import Fraction

from .engine import Order

Campaign = tuple[str, str]


@dataclass
class AdStats:
    campaign: Campaign | None = None
    count: int = 0
    sales: int = 0
    spend: int = 0
    contribution: int = 0

    def add(self, order: Order) -> None:
        self.count += 1
        self.sales += order.net_sales
        self.spend += order.ads
        self.contribution += order.contribution

    @property
    def before_ads(self) -> int:
        return self.contribution + self.spend

    @property
    def spend_percentage(self) -> Fraction | None:
        return Fraction(100 * self.spend, self.sales) if self.sales else None

    @property
    def spend_per_order(self) -> Fraction:
        return Fraction(self.spend, self.count)

    @property
    def roas(self) -> Fraction | None:
        if self.campaign and self.spend:
            return Fraction(self.sales, self.spend)
        return None

    @property
    def break_even_multiple(self) -> Fraction | None:
        if self.sales and self.before_ads > 0:
            return Fraction(self.sales, self.before_ads)
        return None


@dataclass
class AdReport:
    total: AdStats
    groups: list[AdStats]


def analyze(orders: list[Order], assignments: dict[str, Campaign]) -> dict[str, AdReport]:
    totals: dict[str, AdStats] = {}
    groups: dict[str, dict[Campaign | None, AdStats]] = {}
    for order in orders:
        currency = order.currency
        if currency not in totals:
            totals[currency] = AdStats()
            groups[currency] = {}
        totals[currency].add(order)
        campaign = assignments.get(order.order_id)
        group = groups[currency]
        if campaign not in group:
            group[campaign] = AdStats(campaign)
        group[campaign].add(order)
    return {
        currency: AdReport(total, sorted(groups[currency].values(),
                                         key=lambda row: (-row.spend, row.campaign or ())))
        for currency, total in totals.items()
    }
