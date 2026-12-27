from unittest import TestCase

from profitradar.products import ContributionEffects, Product
from profitradar.shopify_order_contribution import Contribution
from profitradar.shopify_sku_alerts import contribution_alerts, threshold_in_kurus


def row(sku, change, effects, currency="TRY"):
    return Product(sku, currency), Product(sku, currency), change, effects


def order(sku, variant, *, complete=False, currency="TRY"):
    return (
        dict(lines=[dict(sku=sku, variant_id=variant)], totals=dict(current_total=dict(currency=currency))),
        Contribution(calculated_order=object() if complete else None),
    )


class ShopifySkuAlertsTests(TestCase):
    def test_threshold_and_main_negative_driver(self):
        losses = [
            row("PRICE", -12000, ContributionEffects(2000, -15000, 1000, 0)),
            row("COST", -10000, ContributionEffects(0, 3000, -8000, -5000)),
            row("MINOR", -9999, ContributionEffects(0, -9999, 0, 0)),
        ]
        alerts, unknown = contribution_alerts(losses, [], [], threshold_in_kurus("100,00"))
        self.assertFalse(unknown)
        self.assertEqual(alerts, [("PRICE", -12000, "Birim net satış", -15000),
                                  ("COST", -10000, "Ürün maliyeti", -8000)])

    def test_incomplete_skus_in_either_period_and_variant_aliases_are_suppressed(self):
        losses = [row(sku, -15000, ContributionEffects(-15000, 0, 0, 0))
                  for sku in ("FIRST", "SECOND", "ALIAS", "ELIGIBLE")]
        first = [order("FIRST", "gid-one"), order("ALIAS", "gid-alias", complete=True),
                 order("ELIGIBLE", "gid-eligible", currency="EUR")]
        second = [order("SECOND", "gid-two"), order(None, "gid-alias")]
        alerts, unknown = contribution_alerts(losses, first, second, 10000)
        self.assertFalse(unknown)
        self.assertEqual(alerts, [("ELIGIBLE", -15000, "Satış adedi", -15000)])

    def test_unidentifiable_order_suppresses_alerts_without_guessing(self):
        losses = [row("A", -15000, ContributionEffects(-15000, 0, 0, 0))]
        self.assertEqual(contribution_alerts(losses, [], [order(None, None)], 10000), ([], True))
        with self.assertRaises(ValueError):
            threshold_in_kurus("0")
