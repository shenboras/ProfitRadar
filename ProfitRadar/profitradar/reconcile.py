"""Compare independently supplied control totals with an existing report."""

import re
from dataclasses import dataclass
from pathlib import Path

from .access import require
from .i18n import InputError, translate
from .reader import PRECISION, parse_amount
from .reports import Results, units
from .tables import precision, read_table

FIELDS = {
    "orders": "orders", "net_sales": "net", "expenses": "variable",
    "contribution": "contribution", "ads": "spend", "product_cost": "cost_amount",
}
Totals = dict[str, dict[str, int]]


@dataclass(frozen=True)
class Difference:
    currency: str
    field: str
    expected: int | None = None
    actual: int | None = None
    internal: bool = False


def load_controls(path: Path) -> Totals:
    controls: Totals = {}

    def add(row: dict[str, str]) -> None:
        code = row["currency"]
        digits = precision(code)
        if code in controls:
            raise InputError("duplicate_currency", code)
        if not re.fullmatch("[1-9][0-9]{0,8}", row["orders"]):
            raise InputError("control_count")
        values = {"orders": int(row["orders"])}
        for field in FIELDS:
            if field == "orders":
                continue
            value = row[field]
            negative = field == "contribution" and value.startswith("-")
            amount = parse_amount(value[1:] if negative else value, digits, field)
            values[field] = -amount if negative else amount
        if values["net_sales"] - values["expenses"] != values["contribution"]:
            raise InputError("control_balance", code)
        controls[code] = values

    read_table(path, {"currency", *FIELDS}, add)
    return controls


def collect(result: Results, mode: str) -> Totals:
    totals: Totals = {}
    for purchase in result.purchases:
        values = totals.setdefault(purchase.currency, {"orders": 0, "product_cost": 0})
        values["orders"] += 1
        values["product_cost"] += purchase.product_cost
    for report in result.reports:
        totals[report.currency] = dict(orders=report.count, net_sales=report.net_sales,
                                       expenses=report.expenses, contribution=report.contribution)
    for order in result.orders:
        values = totals[order.currency]
        values["ads"] = values.get("ads", 0) + order.ads
        if mode == "standard":
            values["product_cost"] = values.get("product_cost", 0) + order.product_cost
    for currency, report in result.advertising.items():
        totals[currency]["ads"] = report.total.spend
    return totals


def compare(expected: Totals, actual: Totals, *, internal: bool = False) -> list[Difference]:
    differences = []
    for code in sorted(expected.keys() | actual.keys()):
        if code not in actual or code not in expected:
            differences.append(Difference(code, "missing_result" if code in expected else "missing_control", internal=internal))
            continue
        for field, value in actual[code].items():
            if value != expected[code][field]:
                differences.append(Difference(code, field, expected[code][field], value, internal))
    return differences


def reconcile(result: Results, mode: str, controls: Totals) -> list[Difference]:
    require("reconcile")
    return _compare_result(result, mode, controls)


def _compare_result(result: Results, mode: str, controls: Totals) -> list[Difference]:
    totals = collect(result, mode)
    differences = compare(controls, totals)
    if mode == "products":
        grouped = {code: {key: sum(getattr(row, key) for row in rows)
                          for key in ("net_sales", "expenses", "contribution")}
                   for code, rows in result.products.items()}
        differences.extend(compare(totals, grouped, internal=True))
    if mode in ("ads", "shopify_ads"):
        ad_totals = {code: dict(orders=ad.total.count, net_sales=ad.total.sales,
                                contribution=ad.total.contribution)
                     for code, ad in result.advertising.items()}
        differences.extend(compare(totals, ad_totals, internal=True))
        grouped = {code: dict(orders=sum(g.count for g in ad.groups),
                              net_sales=sum(g.sales for g in ad.groups),
                              contribution=sum(g.contribution for g in ad.groups),
                              ads=sum(g.spend for g in ad.groups))
                   for code, ad in result.advertising.items()}
        differences.extend(compare(totals, grouped, internal=True))
    return differences


def describe_difference(diff: Difference, lang: str) -> str:
    prefix = translate(lang, "internal_diff") + " · " if diff.internal else ""
    if diff.actual is None or diff.expected is None:
        return prefix + translate(lang, diff.field, diff.currency)
    digits = 0 if diff.field == "orders" else PRECISION[diff.currency]
    return prefix + translate(lang, "control_diff", diff.currency, translate(lang, FIELDS[diff.field]),
                     units(diff.expected, digits, lang), units(diff.actual, digits, lang),
                     units(diff.actual - diff.expected, digits, lang))


def check_file(result: Results, mode: str, path: Path) -> list[Difference]:
    require("reconcile")
    return _compare_result(result, mode, load_controls(path))
