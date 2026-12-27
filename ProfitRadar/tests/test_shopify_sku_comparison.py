from datetime import date
from unittest import TestCase

from profitradar.costs import Expenses
from profitradar.products import ContributionEffects, Product, contribution_effects
from profitradar.shopify_order_contribution import order_contributions, summarize_order_skus
from profitradar.shopify_order_view import render_order_comparison


class ShopifySkuComparisonTests(TestCase):
    @staticmethod
    def snapshot(number, cents, quantities, *, missing_cost=False):
        def money(value):
            return dict(currency="TRY", minor_units=str(value))

        return dict(
            external_id=f"gid://shopify/Order/{number}",
            created_at="2026-12-23T12:00:00Z", financial_status="PAID", cancelled_at=None, taxes_included=False,
            lines=[dict(external_id=f"{number}-{sku}", sku=sku, variant_id=None, quantity=quantity,
                        current_quantity=quantity)
                   for sku, quantity in zip(("A", "UNKNOWN" if missing_cost else "B"), quantities, strict=True)],
            totals=dict(original_subtotal=money(cents), original_shipping=money(0), current_total=money(cents),
                        current_tax=money(0), refunded=money(0)),
        )

    def test_rank_and_reconcile_both_periods_with_missing_orders(self):
        before = [self.snapshot(1, 101, (2, 1)), self.snapshot(2, 100000, (1, 1), missing_cost=True)]
        after = [self.snapshot(3, 103, (1, 2)), self.snapshot(4, 200000, (1, 1))]
        costs = [dict(variant_id=sku, currency="TRY", valid_from=date(2026, 12, 1).isoformat(),
                      valid_to=None, unit_cost=dict(currency="TRY", minor_units=str(amount)))
                 for sku, amount in (("A", 20), ("B", 30))]
        expenses = {f"gid://shopify/Order/{key}": Expenses("TRY", 2, 1, 2, 0, 0, 0) for key in (1, 2, 3)}
        first = order_contributions(before, cost_versions=costs, manual_expenses=expenses)
        second = order_contributions(after, cost_versions=costs, manual_expenses=expenses)
        left = {key: row.contribution for key, row in summarize_order_skus(first)["TRY"].items()}
        right = {key: row.contribution for key, row in summarize_order_skus(second)["TRY"].items()}
        self.assertEqual(left, {"A": 24, "B": 2})
        self.assertEqual(right, {"A": 12, "B": 6})
        self.assertIsNone(first[1].calculated_order)
        self.assertIsNone(second[1].calculated_order)
        self.assertEqual(sum(left.values()), first[0].amount)
        self.assertEqual(sum(right.values()), second[0].amount)
        self.assertEqual(sum(right.values()) - sum(left.values()), second[0].amount - first[0].amount)

        page = render_order_comparison(list(zip(before, first)), list(zip(after, second)),
                                       first_label="İlk dönem", second_label="İkinci dönem")
        breakdown = page.split('id="sku-contribution-changes"', 1)[1]
        self.assertIn("<td>TRY</td><td>−0,08 TRY</td><td>−0,08 TRY</td><td>0,00 TRY</td>", breakdown)
        increases, decreases = breakdown.split("Katkıyı en çok azaltan SKU’lar")
        self.assertIn("<td>B</td><td>0,02 TRY</td><td>0,06 TRY</td><td>+0,04 TRY</td>", increases)
        self.assertIn("<td>A</td><td>0,24 TRY</td><td>0,12 TRY</td><td>−0,12 TRY</td>", decreases)
        self.assertNotIn("UNKNOWN", breakdown)
        original = summarize_order_skus(first)["TRY"]
        current = summarize_order_skus(second)["TRY"]
        self.assertEqual(sum(row.product_cost for row in original.values()), first[0].product_cost)
        self.assertEqual(sum(row.product_cost for row in current.values()), second[0].product_cost)
        effects = [contribution_effects(original[sku], current[sku]) for sku in original]
        self.assertEqual(sum(effect.quantity + effect.net_sales_per_unit + effect.product_cost + effect.shared_expenses
                             for effect in effects), second[0].amount - first[0].amount)
        self.assertIn("Birim net satış etkisi", breakdown)

    def test_effects_match_known_values_and_round_to_actual_contribution(self):
        cases = (
            (Product("A", "TRY", 2, 100, 40, 30), Product("A", "TRY", 3, 200, 80, 60),
             ContributionEffects(30, 50, -15, -5)),
            (Product("B", "TRY", 3, 100, 37, 28), Product("B", "TRY", 2, 75, 29, 25),
             ContributionEffects(-21, 8, -6, 2)),
            (Product("C", "TRY", 1, 100, 20, 10), Product("C", "TRY", 1, 110, 30, 20),
             ContributionEffects(0, 10, -10, 0)),
            (Product("D", "JPY"), Product("D", "JPY", 2, 100, 140, 100), ContributionEffects(-40, 0, 0, 0)),
            (Product("E", "JPY", 2, 100, 140, 100), Product("E", "JPY"), ContributionEffects(40, 0, 0, 0)),
        )
        for before, after, expected in cases:
            with self.subTest(sku=before.sku):
                effects = contribution_effects(before, after)
                self.assertEqual(effects, expected)
                self.assertEqual(effects.quantity + effects.net_sales_per_unit + effects.product_cost
                                 + effects.shared_expenses, after.contribution - before.contribution)

