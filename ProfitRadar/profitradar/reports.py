"""Desktop report inputs and presentation, independent of Tk."""

from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from .access import require
from .ads import AdReport, analyze
from .campaigns import load_campaigns
from .costs import load_catalog, load_expenses
from .engine import Order, Report, summarize
from .i18n import translate
from .products import Product, summarize_products
from .reader import PRECISION, load_orders
from .shopify import Purchase, build_orders, load_purchases

AD_MODES = ("ads", "shopify_ads")
FIELDS = {
    "standard": ("orders",),
    "cost": ("orders", "sku"),
    "full": ("orders", "sku", "expenses"),
    "products": ("orders", "sku", "expenses"),
    "ads": ("orders",),
    "shopify_ads": ("orders", "sku", "expenses"),
}
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def examples(mode: str) -> dict[str, Path]:
    source = {"standard": "orders.csv", "ads": "orders.csv", "products": "products.csv"}.get(mode, "shopify.csv")
    names = (source, "sku_costs.csv", "expenses.csv")
    files = {field: EXAMPLES / name for field, name in zip(FIELDS[mode], names)}
    if mode in AD_MODES:
        files["campaigns"] = EXAMPLES / ("campaigns.csv" if mode == "ads" else "shopify_campaigns.csv")
    return files


@dataclass
class Results:
    reports: list[Report]
    purchases: list[Purchase]
    products: dict[str, list[Product]] = field(default_factory=dict)
    advertising: dict[str, AdReport] = field(default_factory=dict)
    orders: list[Order] = field(default_factory=list)


def calculate(mode: str, files: dict[str, Path]) -> Results:
    require(mode)
    return _calculate(mode, files)


def _calculate(mode: str, files: dict[str, Path]) -> Results:
    if mode in ("standard", "ads"):
        orders = load_orders(files["orders"])
    else:
        purchases = load_purchases(
            files["orders"], load_catalog(files["sku"]), include_items=mode == "products"
        )
        if mode == "cost":
            return Results([], purchases)
        orders = build_orders(purchases, load_expenses(files["expenses"]))
        if mode == "products":
            products = summarize_products(orders, {p.name: p.items for p in purchases})
            return Results(summarize(orders), [], products, orders=orders)
    if mode in AD_MODES:
        assignments = {}
        if "campaigns" in files:
            assignments = load_campaigns(files["campaigns"], {o.order_id for o in orders})
        return Results(summarize(orders), [], advertising=analyze(orders, assignments), orders=orders)
    return Results(summarize(orders), [], orders=orders)


def units(value: int, digits: int, lang: str) -> str:
    if not digits:
        return str(value)
    whole, fraction = divmod(abs(value), 10 ** digits)
    separator = "." if lang == "en" else ","
    return f"{'-' if value < 0 else ''}{whole}{separator}{fraction:0{digits}d}"


def percentage(value: Fraction | None, lang: str) -> str:
    if value is None:
        return translate(lang, "undefined")
    number = units(round(value * 100), 2, lang)
    return "%" + number if lang == "tr" else number + "%"


def money(value: int, currency: str, lang: str) -> str:
    return f"{units(value, PRECISION[currency], lang)} {currency}"


def metrics(report: Report, lang: str) -> dict[str, str]:
    return {
        "net": money(report.net_sales, report.currency, lang),
        "variable": money(report.expenses, report.currency, lang),
        "contribution": money(report.contribution, report.currency, lang),
        "rate": percentage(report.percentage, lang),
    }


def details(report: Report, lang: str) -> str:
    total = money(sum(report.losses.values()), report.currency, lang)
    lines = [f"{translate(lang, 'loss')} ({len(report.losses)}): {total}"]
    lines.extend(f"{name}   {money(amount, report.currency, lang)}"
                 for name, amount in report.losses.items())
    even = ", ".join(report.break_even) or translate(lang, "none")
    lines.append(f"\n{translate(lang, 'even')}: {even}")
    return "\n".join(lines)


def product_headers(lang: str) -> tuple[str, ...]:
    return ("SKU", *(translate(lang, key) for key in ("units", "net", "variable", "contribution", "rate")))


def product_values(product: Product, lang: str) -> tuple[str, ...]:
    digits = PRECISION[product.currency]
    return (product.sku, str(product.quantity), units(product.net_sales, digits, lang),
            units(product.expenses, digits, lang), units(product.contribution, digits, lang),
            percentage(product.percentage, lang))


def ad_metrics(report: AdReport, currency: str, lang: str) -> dict[str, str]:
    total = report.total
    return {
        "spend": money(total.spend, currency, lang),
        "share": percentage(total.spend_percentage, lang),
        "before_ads": money(total.before_ads, currency, lang),
        "contribution": money(total.contribution, currency, lang),
    }


def ad_details(report: AdReport, currency: str, lang: str) -> str:
    def multiple(value: Fraction | None) -> str:
        if value is None:
            return translate(lang, "undefined")
        return units(round(value * 100), 2, lang) + "×"

    def amount(value: int) -> str:
        return money(value, currency, lang)

    lines = [translate(lang, "allocated")]
    rows = [report.total, *report.groups]
    if len(report.groups) == 1 and report.groups[0].campaign is None:
        rows = [report.total]
    for row in rows:
        if row.campaign:
            title = " / ".join(row.campaign)
        else:
            title = translate(lang, "overall" if row is report.total else "unassigned")
        lines.extend([
            "",
            f"{title}   ·   {translate(lang, 'orders')}: {row.count}",
            f"{translate(lang, 'net')}: {amount(row.sales)}   ·   {translate(lang, 'spend')}: {amount(row.spend)}",
            f"{translate(lang, 'before_ads')}: {amount(row.before_ads)}   ·   "
            f"{translate(lang, 'contribution')}: {amount(row.contribution)}",
            f"{translate(lang, 'per_order')}: {amount(round(row.spend_per_order))}   ·   "
            f"{translate(lang, 'share')}: {percentage(row.spend_percentage, lang)}",
            f"{translate(lang, 'threshold')}: {multiple(row.break_even_multiple)}",
        ])
        if row.campaign:
            lines.append(f"ROAS: {multiple(row.roas)}")
    return "\n".join(lines)
