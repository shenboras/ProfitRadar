from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Event
from unittest.mock import patch
import unittest

from profitradar.contracts import ContractError
from profitradar.shopify_price_batch import ShopifyPriceBatch
from profitradar.shopify_prices import ShopifyError
from . import test_shopify_bulk_editor


class BatchShopify:
    shop = "nexvora-test.myshopify.com"
    variants = {sku: f"gid://shopify/ProductVariant/{i}" for i, sku in enumerate("ABC", start=41)}

    def __init__(self):
        self.prices = {gid: "8000" for gid in self.variants.values()}
        self.writes = []
        self.fail_gid = None

    def read(self, variant, currency):
        gid = self.variants[variant]
        return dict(shop=self.shop, variant_gid=gid, product_gid="gid://shopify/Product/9",
                    price=self.prices[gid])

    def write(self, target, currency, price):
        gid = target["variant_gid"]
        self.writes.append(gid)
        if gid == self.fail_gid:
            raise ShopifyError("Test mutation rejected.")
        self.prices[gid] = price


class ShopifyPriceBatchTests(unittest.TestCase):
    def setUp(self):
        setup = test_shopify_bulk_editor.ShopifyBulkEditorTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.scope = setup.scope
        self.series = "batch-fixture"
        self.shop = BatchShopify()
        self.editor = ShopifyPriceBatch(setup.database, self.shop)
        original = deepcopy(setup.editor.read_revision(*self.scope, setup.series, 1)["batch"])
        original["batch_id"] = self.series
        eur = [row for row in original["cost_versions"] if row["variant_id"] == "A" and row["currency"] == "EUR"]
        original["cost_versions"].extend(row | {"variant_id": variant} for variant in "BC" for row in eur)
        self.editor.start_series(*self.scope, original)
        self.editor.grant_cost_approval(*self.scope)
        for variant in "ABC":
            self.editor.map_variant(*self.scope, "batch-test", variant, variant)
            event = f"cost-for-{variant}"
            self.editor.receive(*self.scope, dict(
                schema_version=1, event_id=event, supplier_id="batch-test", supplier_sku=variant,
                observed_on=setup.inputs["effective_on"], source_ref="batch-fixture", currency="EUR",
                previous_cost=dict(currency="EUR", minor_units="5000"),
                new_cost=dict(currency="EUR", minor_units="5500"),
            ))
            self.editor.approve_and_apply(*self.scope, self.series, event, variant_id=variant,
                                          new_cost=dict(currency="EUR", minor_units="5500"),
                                          valid_from=setup.inputs["effective_on"])
        self.inputs = [setup.inputs | {"revision": 4, "variant_id": sku} for sku in "ABC"]

    def test_single_confirmation_and_concurrent_replay(self):
        preview = self.editor.propose_batch(*self.scope, self.series, self.inputs)
        self.assertEqual([row["proposed_price"] for row in preview["items"]], ["9287"] * 3)
        with self.assertRaisesRegex(ContractError, "açık onay"):
            self.editor.apply_batch(*self.scope, self.series, preview["batch_id"], confirmed=False)
        with self.assertRaisesRegex(ContractError, "yalnızca toplu onay"):
            self.editor.apply_price(*self.scope, self.series, preview["items"][0]["proposal_id"],
                                    confirmed=True, proposed_price="9287")
        self.assertEqual(self.shop.writes, [])

        def apply(_):
            return self.editor.apply_batch(*self.scope, self.series, preview["batch_id"], confirmed=True)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(apply, range(8)))
        reopened = ShopifyPriceBatch(self.setup.database, self.shop)
        self.assertEqual(reopened.apply_batch(*self.scope, self.series, preview["batch_id"],
                                              confirmed=True)["state"], "completed")
        self.assertEqual(self.shop.writes, list(self.shop.variants.values()))

    def test_preflight_rejects_every_write_on_stale_sku(self):
        preview = self.editor.propose_batch(*self.scope, self.series, self.inputs)
        self.shop.prices[self.shop.variants["B"]] = "8100"
        outcome = self.editor.apply_batch(*self.scope, self.series, preview["batch_id"], confirmed=True)
        self.assertEqual([row["state"] for row in outcome["items"]],
                         ["not_attempted", "rejected", "not_attempted"])
        self.assertEqual(self.shop.writes, [])

    def test_failed_second_keeps_first_and_does_not_send_third(self):
        preview = self.editor.propose_batch(*self.scope, self.series, self.inputs)
        self.shop.fail_gid = self.shop.variants["B"]
        outcome = self.editor.apply_batch(*self.scope, self.series, preview["batch_id"], confirmed=True)
        self.assertEqual(outcome["state"], "stopped")
        self.assertEqual([row["state"] for row in outcome["items"]],
                         ["verified", "pending", "not_attempted"])
        self.assertEqual(self.editor.apply_batch(*self.scope, self.series, preview["batch_id"],
                                                 confirmed=True), outcome)
        self.assertEqual(self.shop.writes, [self.shop.variants["A"], self.shop.variants["B"]])
        self.assertEqual(list(self.shop.prices.values()), ["9287", "8000", "8000"])

    def test_resume_only_unsent_and_no_replays(self):
        parent = self.editor.propose_batch(*self.scope, self.series, self.inputs)
        batch_id = parent["batch_id"]
        self.shop.fail_gid = self.shop.variants["B"]
        original = self.editor.apply_batch(*self.scope, self.series, batch_id, confirmed=True)
        self.assertEqual(self.editor.recoverable_batches(*self.scope, self.series)[0]["pending"], ["C"])

        reopened = ShopifyPriceBatch(self.setup.database, self.shop)
        self.shop.prices[self.shop.variants["C"]] = "8050"
        with ThreadPoolExecutor(max_workers=4) as pool:
            previews = list(pool.map(lambda _: reopened.preview_remaining(*self.scope, self.series, batch_id),
                                     range(6)))
        child = previews[0]
        self.assertTrue(all(item == child for item in previews))
        item, = child["items"]
        self.assertEqual((item["scenario"]["variant_id"], item["current_price"]), ("C", "8050"))
        with self.assertRaisesRegex(ContractError, "açık onay"):
            reopened.apply_batch(*self.scope, self.series, child["batch_id"], confirmed=False)
        self.assertEqual(self.shop.writes, [self.shop.variants["A"], self.shop.variants["B"]])

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: reopened.apply_batch(*self.scope, self.series, child["batch_id"],
                                                          confirmed=True), range(6)))
        result = reopened.apply_batch(*self.scope, self.series, child["batch_id"], confirmed=True)
        self.assertEqual(result["state"], "completed")
        self.assertEqual(reopened.apply_batch(*self.scope, self.series, batch_id, confirmed=True), original)
        self.assertEqual(self.shop.writes, list(self.shop.variants.values()))
        self.assertEqual(reopened.recoverable_batches(*self.scope, self.series), [])
        history = reopened.batch_history(*self.scope, self.series)
        self.assertEqual([row["batch_id"] for row in history], [child["batch_id"], batch_id])
        self.assertEqual(history[0]["parent_batch_id"], batch_id)
        self.assertEqual([row["state"] for row in history[1]["items"]],
                         ["verified", "pending", "not_attempted"])
        self.assertEqual(history[0]["items"][0]["current_price"], "8050")
        self.assertEqual(history[0]["items"][0]["state"], "verified")
        self.assertEqual(self.shop.writes, list(self.shop.variants.values()))
        other_actor = ("other-operator", *self.scope[1:])
        reopened.grant(*other_actor)
        reopened.grant_price_editor(*other_actor)
        self.assertEqual(reopened.batch_history(*other_actor, self.series), [])

    def test_active_worker_is_fenced_and_inflight_variant_is_not_reused(self):
        parent = self.editor.propose_batch(*self.scope, self.series, self.inputs)
        batch_id = parent["batch_id"]
        started, release = Event(), Event()
        original_write = self.shop.write

        def hold_first(target, currency, price):
            started.set()
            if not release.wait(5):
                raise AssertionError("test timed out waiting to release write")
            original_write(target, currency, price)

        with ThreadPoolExecutor(max_workers=1) as pool:
            with patch.object(self.shop, "write", side_effect=hold_first):
                future = pool.submit(self.editor.apply_batch, *self.scope, self.series, batch_id, confirmed=True)
                try:
                    self.assertTrue(started.wait(5))
                    remaining = self.editor.preview_remaining(*self.scope, self.series, batch_id)
                    self.assertEqual([row["scenario"]["variant_id"] for row in remaining["items"]], ["B", "C"])
                finally:
                    release.set()
                result = future.result(timeout=6)
        self.assertEqual(result["state"], "stopped")
        self.assertEqual(self.shop.writes, [self.shop.variants["A"]])
        self.editor.apply_batch(*self.scope, self.series, remaining["batch_id"], confirmed=True)
        self.assertEqual(self.shop.writes, list(self.shop.variants.values()))

    def test_continuation_rejects_remapped_variant(self):
        preview = self.editor.propose_batch(*self.scope, self.series, self.inputs)
        self.shop.fail_gid = self.shop.variants["B"]
        self.editor.apply_batch(*self.scope, self.series, preview["batch_id"], confirmed=True)
        self.shop.variants = self.shop.variants | {"C": "gid://shopify/ProductVariant/99"}
        self.shop.prices[self.shop.variants["C"]] = "8000"
        with self.assertRaisesRegex(ContractError, "eşlemesi değişti"):
            self.editor.preview_remaining(*self.scope, self.series, preview["batch_id"])
        self.assertEqual(self.shop.writes, [self.shop.variants["A"], self.shop.variants["B"]])
