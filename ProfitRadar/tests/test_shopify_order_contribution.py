from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from profitradar.shopify_order_contribution import order_contributions


class ShopifyOrderContributionTests(TestCase):
    def setUp(self):
        state = TemporaryDirectory()
        self.addCleanup(state.cleanup)
        root = Path(state.name)
        self.costs, self.expenses = root / "costs.csv", root / "expenses.csv"
        self.costs.write_text("sku,currency,unit_cost,valid_from\nA,TRY,100.00,2026-12-01\n"
                              "A,TRY,120.00,2026-12-24\nB,EUR,10.00,2026-12-01\n")
        self.expenses.write_text("order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost\n"
                                 "gid://shopify/Order/1,TRY,15.00,5.00,10.00,0,0,0\n")

    @staticmethod
    def sample(date, taxes_included=True):
        def money(cents):
            return dict(currency="TRY", minor_units=str(cents))

        return dict(
            external_id="gid://shopify/Order/1", created_at=date, financial_status="PAID",
            cancelled_at=None, taxes_included=taxes_included,
            lines=[dict(sku="A", variant_id="gid://shopify/ProductVariant/1", external_id="line",
                        quantity=2, current_quantity=2)],
            totals=dict(original_subtotal=money(33000 if taxes_included else 30000),
                        original_shipping=money(0), current_total=money(33000),
                        current_tax=money(3000), refunded=money(0)),
        )

    def test_cost_at_store_midnight_uses_new_version_and_tax_exactly_once(self):
        before = self.sample("2026-12-23T20:59:59+00:00")
        after = self.sample("2026-12-23T21:00:00+00:00", taxes_included=False)
        results = order_contributions([before, after], costs_path=self.costs, expenses_path=self.expenses,
                                      timezone="Europe/Istanbul")
        self.assertEqual([(row.product_cost, row.amount) for row in results], [(20000, 7000), (24000, 3000)])

    def test_missing_sku_or_expenses_and_unreconciled_totals(self):
        order = self.sample("2026-12-25T10:00:00Z")
        missing = deepcopy(order)
        missing["lines"][0]["sku"] = "B"
        mismatched = deepcopy(order)
        mismatched["totals"]["current_total"]["minor_units"] = "33001"
        no_cost, no_expenses, unreconciled = order_contributions(
            [missing, order, mismatched], costs_path=self.costs,
        )
        self.assertIsNone(no_cost.product_cost)
        self.assertIn("Eksik SKU maliyeti (2026-12-25): B", no_cost.warning)
        self.assertIsNone(no_expenses.amount)
        self.assertEqual(no_expenses.product_cost, 24000)
        self.assertIn("giderleri eksik", no_expenses.warning)
        self.assertIsNone(unreconciled.amount)
        self.assertIn("mutabakat", unreconciled.warning)

    def test_revision_catalog_respects_end_dates_and_uses_exact_variant(self):
        order = self.sample("2026-12-23T12:00:00Z")
        key = order["lines"][0]["variant_id"]
        versions = [dict(variant_id=key, currency="TRY", valid_from="2026-12-01", valid_to="2026-12-24",
                         unit_cost=dict(currency="TRY", minor_units="11000"))]
        after = order | {"created_at": "2026-12-24T12:00:00Z"}
        before_result, after_result = order_contributions(
            [order, after], cost_versions=versions, expenses_path=self.expenses,
        )
        self.assertEqual(before_result.amount, 5000)
        self.assertIsNone(after_result.amount)
        self.assertIn("Eksik SKU maliyeti", after_result.warning)

    def test_refund_or_quantity_edit_blocks_contribution(self):
        refunded = self.sample("2026-12-25T10:00:00Z")
        refunded["totals"]["refunded"]["minor_units"] = "16000"
        edited = self.sample("2026-12-25T10:00:00Z")
        edited["lines"][0]["current_quantity"] = 1
        results = order_contributions([refunded, edited], costs_path=self.costs, expenses_path=self.expenses)
        self.assertTrue(all(row.amount is None for row in results))
        self.assertIn("İade", results[0].warning)
        self.assertIn("mutabakat", results[1].warning)
