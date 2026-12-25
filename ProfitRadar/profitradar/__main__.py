import argparse
import sys
from fractions import Fraction
from pathlib import Path

from . import DISPLAY_VERSION
from .access import require
from .engine import Report
from .export import save_reports
from .i18n import LANGUAGES
from .reports import Results, ad_details, calculate, money, percentage, product_headers, product_values, units
from .shopify import Purchase


def format_units(value: int, digits: int) -> str:
    return units(value, digits, "tr")


def format_percentage(value: Fraction | None) -> str:
    return percentage(value, "tr")


def render(report: Report) -> str:
    def amount(value: int) -> str:
        return money(value, report.currency, "tr")

    lines = [
        f"{report.currency} | {report.count} sipariş",
        f"Net satış: {amount(report.net_sales)}",
        f"Değişken gider: {amount(report.expenses)}",
        f"Katkı: {amount(report.contribution)}",
        f"Katkı oranı: {format_percentage(report.percentage)}",
        f"Zararlı siparişler ({len(report.losses)}): {amount(sum(report.losses.values()))}",
    ]
    lines.extend(f"  {key}: {amount(value)}" for key, value in report.losses.items())
    lines.append("Başabaş: " + (", ".join(report.break_even) or "yok"))
    return "\n".join(lines)


def render_costs(purchases: list[Purchase]) -> str:
    lines = ["Sipariş başına ürün maliyeti (stok geri kazanımı öncesi)"]
    for purchase in purchases:
        amount = money(purchase.product_cost, purchase.currency, "tr")
        lines.append(f"{purchase.name}: {amount}")
    return "\n".join(lines)


def render_products(result: Results) -> str:
    lines = ["SKU bazında tahmini katkı"]
    for report in result.reports:
        lines.extend(["", report.currency, " | ".join(product_headers("tr"))])
        for product in result.products[report.currency]:
            lines.append(" | ".join(product_values(product, "tr")))
        lines.append(f"Toplam katkı: {money(report.contribution, report.currency, 'tr')}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"ProfitRadar v{DISPLAY_VERSION} — Sipariş katkı raporu")
    parser.add_argument("--version", action="version", version=f"ProfitRadar {DISPLAY_VERSION}")
    parser.add_argument("file", type=Path, metavar="CSV", help="UTF-8 sipariş dosyası")
    parser.add_argument("--sku-costs", type=Path, metavar="CSV",
                        help="Shopify siparişleri için SKU birim maliyetleri")
    parser.add_argument("--expenses", type=Path, metavar="CSV",
                        help="Shopify katkı raporu için sipariş giderleri")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--ads", action="store_true", help="Reklam analizi")
    parser.add_argument("--campaigns", type=Path, metavar="CSV",
                        help="Reklam analizi için sipariş-kampanya eşleştirmeleri")
    modes.add_argument("--products", action="store_true",
                        help="Shopify ürün katkısı (Lineitem price gerekli)")
    parser.add_argument("--xlsx", type=Path, help="Excel çıktı dosyası")
    parser.add_argument("--pdf", type=Path, help="PDF çıktı dosyası")
    parser.add_argument("--export-lang", choices=LANGUAGES, default="tr", help="Dosya dili")
    parser.add_argument("--overwrite", action="store_true", help="Mevcut çıktıları değiştir")
    parser.add_argument("--branded", action="store_true", help="Pro lisans sahibini çıktıya ekle")
    args = parser.parse_args()
    if args.branded and not (args.pdf or args.xlsx):
        parser.error("--branded için --pdf veya --xlsx gerekli")
    if args.campaigns and not args.ads:
        parser.error("--campaigns için --ads gerekli")
    if args.ads and args.sku_costs and not args.expenses:
        parser.error("Shopify reklam analizi için --expenses gerekli")
    if args.products and not (args.sku_costs and args.expenses):
        parser.error("--products için --sku-costs ve --expenses gerekli")
    if args.expenses and not args.sku_costs:
        parser.error("--expenses için --sku-costs gerekli")
    mode = "standard"
    files = {"orders": args.file}
    if args.sku_costs:
        mode = "cost"
        files["sku"] = args.sku_costs
    if args.expenses:
        mode = "products" if args.products else "full"
        files["expenses"] = args.expenses
    if args.ads:
        mode = "shopify_ads" if args.sku_costs else "ads"
        if args.campaigns:
            files["campaigns"] = args.campaigns
    targets = {k: p for k, p in (("xlsx", args.xlsx), ("pdf", args.pdf)) if p}
    try:
        if any(p.resolve() == f.resolve() for p in targets.values() for f in files.values()):
            parser.error("Kaynak dosya korunuyor")
        for kind in targets:
            require(kind)
        result = calculate(mode, files)
        if targets:
            save_reports(result, mode, args.export_lang, targets, overwrite=args.overwrite,
                         branded=args.branded)
    except (OSError, ValueError) as error:
        print(f"Hata: {error}", file=sys.stderr)
        return 1
    if result.advertising:
        for report in result.reports:
            print(report.currency)
            print(ad_details(result.advertising[report.currency], report.currency, "tr"))
    elif result.products:
        print(render_products(result))
    elif result.purchases:
        print(render_costs(result.purchases))
    else:
        print("\n\n".join(map(render, result.reports)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
