"""A snapshot shared by Excel and PDF, with exact values and localized display."""

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from .ads import AdStats
from .i18n import translate
from .reader import PRECISION
from .reports import Results, percentage, units


@dataclass(frozen=True)
class Number:
    value: Decimal
    text: str
    pattern: str


Cell = str | int | Number
Row = tuple[Cell, ...]


@dataclass
class Section:
    currency: str
    title: str
    note: str
    summary: list[tuple[str, Cell]]
    headers: list[str]
    rows: list[Row]


def sections(results: Results, mode: str, lang: str) -> list[Section]:
    currencies = {p.currency for p in results.purchases} | {r.currency for r in results.reports}
    return [make_section(results, mode, lang, code) for code in sorted(currencies)]


def make_section(results: Results, mode: str, lang: str, code: str) -> Section:
    digits = PRECISION[code]

    def tr(key: str) -> str:
        return translate(lang, key)

    def amount(value: int) -> Number:
        pattern = "#,##0" + ("." + "0" * digits if digits else "")
        return Number(Decimal(units(value, digits, "en")), units(value, digits, lang), pattern)

    def rate(value: Fraction | None) -> Cell:
        if value is None:
            return tr("undefined")
        return Number(Decimal(round(value * 100)).scaleb(-4), percentage(value, lang), "0.00%")

    def multiple(value: Fraction | None) -> Cell:
        if value is None:
            return tr("undefined")
        scaled = round(value * 100)
        return Number(Decimal(scaled).scaleb(-2), units(scaled, 2, lang) + "×", '0.00"×"')

    def ad_row(group: AdStats) -> Row:
        channel, campaign = group.campaign or (tr("unassigned"), "—")
        return (channel, campaign, group.count, amount(group.sales), amount(group.spend),
                amount(round(group.spend_per_order)), rate(group.spend_percentage),
                amount(group.before_ads), amount(group.contribution),
                multiple(group.roas) if group.campaign else "—", multiple(group.break_even_multiple))

    title = tr(mode)
    if results.purchases:
        purchases = [p for p in results.purchases if p.currency == code]
        return Section(code, title, tr("before"),
                       [(tr("orders"), len(purchases)),
                        (tr("cost_amount"), amount(sum(p.product_cost for p in purchases)))],
                       [tr("order"), tr("day"), tr("cost_amount")],
                       [(p.name, p.created.isoformat(), amount(p.product_cost)) for p in purchases])

    report = next(r for r in results.reports if r.currency == code)
    summary: list[tuple[str, Cell]] = [
        (tr("orders"), report.count), (tr("net"), amount(report.net_sales)),
        (tr("variable"), amount(report.expenses)), (tr("contribution"), amount(report.contribution)),
        (tr("rate"), rate(report.percentage)),
    ]
    if results.advertising:
        ads = results.advertising[code]
        total = ads.total
        summary.extend([(tr("spend"), amount(total.spend)), (tr("share"), rate(total.spend_percentage)),
                        (tr("before_ads"), amount(total.before_ads)),
                        (tr("per_order"), amount(round(total.spend_per_order))),
                        (tr("threshold"), multiple(total.break_even_multiple))])
        headers = [tr(k) for k in ("channel", "campaign", "orders", "net", "spend", "per_order",
                                   "share", "before_ads", "contribution")] + ["ROAS", tr("threshold")]
        return Section(code, title, tr("allocated"), summary, headers, [ad_row(g) for g in ads.groups])

    if results.products:
        headers = ["SKU", tr("units"), tr("net"), tr("variable"), tr("contribution"), tr("rate")]
        rows = [(p.sku, p.quantity, amount(p.net_sales), amount(p.expenses),
                 amount(p.contribution), rate(p.percentage)) for p in results.products[code]]
        return Section(code, title, tr("estimate"), summary, headers, rows)

    summary.extend([(tr("loss"), len(report.losses)), (tr("loss") + f" ({code})", amount(sum(report.losses.values()))),
                    (tr("even"), len(report.break_even))])
    headers = [tr(k) for k in ("order", "day", "net", "variable", "contribution")]
    rows = [(o.order_id, o.date.isoformat(), amount(o.net_sales), amount(o.expenses),
             amount(o.contribution)) for o in results.orders if o.currency == code]
    return Section(code, title, "", summary, headers, rows)
