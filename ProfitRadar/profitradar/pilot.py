"""Local acceptance checks. No uploads or customer identifiers in the evidence."""

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from . import DISPLAY_VERSION
from .i18n import InputError, translate
from .access import require
from .reconcile import _compare_result, describe_difference, load_controls
from .reports import EXAMPLES, _calculate, examples

SUITES = {"standard": ("standard", "ads"), "shopify": ("cost", "full", "products", "shopify_ads")}


def _run_suite(suite: str, files: dict[str, Path], controls: Path) -> list[dict]:
    expected = load_controls(controls)
    checks = []
    for mode in SUITES[suite]:
        start = perf_counter()
        result = _calculate(mode, files)
        differences = _compare_result(result, mode, expected)
        elapsed = round((perf_counter() - start) * 1000, 3)
        del result
        print(f"{translate('tr', mode)} | {elapsed} ms | " + ("FARK" if differences else "EŞLEŞTİ"))
        for diff in differences:
            print("  " + describe_difference(diff, "tr"))
        checks.append({"mode": mode, "elapsed_ms": elapsed, "match": not differences,
                       "differences": [{"currency": d.currency, "field": d.field, "internal": d.internal} for d in differences]})
    return checks


def save_evidence(path: Path, evidence: dict) -> None:
    if path.suffix.lower() != ".json":
        raise InputError("suffix", ".json")
    data = json.dumps(evidence, indent=2, ensure_ascii=False) + "\n"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=f"ProfitRadar v{DISPLAY_VERSION} · Yerel pilot kontrolü")
    parser.add_argument("--version", action="version", version=f"ProfitRadar {DISPLAY_VERSION}")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Altı modu sentetik örneklerle dene")
    source.add_argument("--standard", type=Path, help="Standart sipariş CSV")
    source.add_argument("--shopify", type=Path, help="Lineitem price içeren Shopify CSV")
    parser.add_argument("--controls", type=Path, help="Bağımsız kontrol toplamları CSV")
    parser.add_argument("--sku-costs", type=Path)
    parser.add_argument("--expenses", type=Path)
    parser.add_argument("--campaigns", type=Path)
    parser.add_argument("--json", type=Path, help="Yeni yerel pilot kayıt dosyası")
    args = parser.parse_args()
    if args.demo and any((args.controls, args.sku_costs, args.expenses, args.campaigns)):
        parser.error("--demo ile harici girdiler kullanılamaz")
    if not args.demo and not args.controls:
        parser.error("--controls gerekli")
    if args.standard and (args.sku_costs or args.expenses):
        parser.error("Standart CSV için Shopify dosyası kullanılamaz")
    if args.shopify and not (args.sku_costs and args.expenses):
        parser.error("Shopify için --sku-costs ve --expenses gerekli")

    checks = []
    try:
        if args.demo:
            print("Sentetik prova")
            for suite, mode in [("standard", "ads"), ("shopify", "shopify_ads")]:
                files = examples(mode)
                if suite == "shopify":
                    files["orders"] = EXAMPLES / "products.csv"
                checks.extend(_run_suite(suite, files, EXAMPLES / f"control_{suite}.csv"))
        else:
            require("reconcile")
            files = {"orders": args.standard or args.shopify}
            if args.shopify:
                files.update(sku=args.sku_costs, expenses=args.expenses)
            if args.campaigns:
                files["campaigns"] = args.campaigns
            checks = _run_suite("shopify" if args.shopify else "standard", files, args.controls)
        matched = all(check["match"] for check in checks)
        if args.json:
            save_evidence(args.json, {
                "version": DISPLAY_VERSION, "utc": datetime.now(UTC).isoformat(),
                "source": "demo" if args.demo else "local",
                "campaign_mapping": args.demo or bool(args.campaigns),
                "totals_match": matched, "checks": checks,
            })
    except (OSError, ValueError) as error:
        print(f"Pilot tamamlanamadı: {error}", file=sys.stderr)
        return 1
    return 0 if matched else 3


if __name__ == "__main__":
    raise SystemExit(main())
