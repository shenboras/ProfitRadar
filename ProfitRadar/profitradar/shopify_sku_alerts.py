"""Coverage checks and primary drivers for SKU contribution alerts."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import chain

from .products import ContributionEffects, Product, contribution_effects
from .reader import parse_amount
from .shopify_order_contribution import summarize_order_skus

DEFAULT_THRESHOLD = "100"
_DRIVERS = (
    ("Satış adedi", "quantity"),
    ("Birim net satış", "net_sales_per_unit"),
    ("Ürün maliyeti", "product_cost"),
    ("Giderler", "shared_expenses"),
)


def threshold_in_kurus(amount):
    value = parse_amount(amount.strip().replace(",", "."), 2, "alert_threshold")
    if value == 0:
        raise ValueError("Uyarı eşiği sıfırdan büyük olmalı.")
    return value


def _excluded_skus(first, second):
    aliases = defaultdict(set)
    excluded = set()
    excluded_variants = set()
    unknown_identity = False
    for order, contribution in chain(first, second):
        if order["totals"]["current_total"]["currency"] != "TRY":
            continue
        lines = order["lines"]
        incomplete = contribution.calculated_order is None
        if incomplete and not lines:
            unknown_identity = True
        for line in lines:
            sku, variant = line["sku"], line["variant_id"]
            if variant and sku:
                aliases[variant].add(sku)
            if incomplete:
                if variant:
                    excluded_variants.add(variant)
                if sku:
                    excluded.add(sku)
                if not sku and not variant:
                    unknown_identity = True
    for variant in excluded_variants:
        excluded.update(aliases[variant])
        excluded.add(variant)
    return excluded, unknown_identity


def contribution_alerts(losses, first, second, threshold):
    excluded, unknown_identity = _excluded_skus(first, second)
    if unknown_identity:
        return [], True
    alerts = []
    for previous, _, delta, effects in losses:
        if delta <= -threshold and previous.sku not in excluded:
            reason, impact = min(((label, getattr(effects, field)) for label, field in _DRIVERS),
                                 key=lambda driver: driver[1])
            alerts.append((previous.sku, delta, reason, impact))
    return alerts, False


@dataclass(frozen=True)
class SkuComparison:
    changes: dict[str, list[tuple[Product, Product, int, ContributionEffects]]]
    alerts: list[tuple[str, int, str, int]]
    unknown_identity: bool


def compare_skus(first, second, threshold):
    before = summarize_order_skus(contribution for _, contribution in first)
    after = summarize_order_skus(contribution for _, contribution in second)
    changes = {}
    for currency in sorted(before.keys() & after.keys()):
        left, right = before[currency], after[currency]
        rows = []
        for sku in sorted(left.keys() | right.keys()):
            old = left.get(sku) or Product(sku, currency)
            new = right.get(sku) or Product(sku, currency)
            rows.append((old, new, new.contribution - old.contribution, contribution_effects(old, new)))
        changes[currency] = rows
    losses = sorted((row for row in changes.get("TRY", ()) if row[2] < 0),
                    key=lambda row: (row[2], row[0].sku))
    alerts, unknown = contribution_alerts(losses, first, second, threshold) if "TRY" in changes else ([], False)
    return SkuComparison(changes, alerts, unknown)
