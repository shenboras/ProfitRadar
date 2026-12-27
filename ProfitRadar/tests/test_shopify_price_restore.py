from concurrent.futures import ThreadPoolExecutor
import unittest

from profitradar.contracts import ContractError
from profitradar.shopify_bulk_editor import ShopifyBulkEditor
from . import test_shopify_bulk_editor


class ShopifyPriceRestoreTests(unittest.TestCase):
    def setUp(self):
        setup = test_shopify_bulk_editor.ShopifyBulkEditorTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.editor = setup.editor
        self.original = setup.preview()
        self.assertEqual(setup.apply(self.original)["state"], "verified")

    def restore(self):
        return self.editor.propose_restore(*self.setup.scope, self.setup.series, self.original["proposal_id"])

    def test_history_and_repeat_restore_after_reopen(self):
        draft = self.restore()
        self.assertEqual(draft, self.restore())
        self.assertEqual((draft["current_price"], draft["proposed_price"]), ("9287", "8000"))
        with self.assertRaisesRegex(ContractError, "açık onay"):
            self.setup.apply(draft, confirmed=False)
        self.assertEqual(len(self.setup.shop.mutations), 1)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: self.setup.apply(draft), range(8)))
        reopened = ShopifyBulkEditor(self.setup.database, self.setup.adapter)
        self.assertEqual(self.setup.apply(draft, service=reopened)["state"], "verified")
        writes = [call["variants"][0]["price"] for call in self.setup.shop.mutations]
        self.assertEqual(writes, ["92.87", "80.00"])
        history = reopened.price_history(*self.setup.scope, self.setup.series)
        self.assertEqual([row["proposal_id"] for row in history], [draft["proposal_id"], self.original["proposal_id"]])
        self.assertEqual(history[0]["undo_of"], self.original["proposal_id"])
        self.assertFalse(any(row["can_restore"] for row in history))
        self.assertEqual(reopened.propose_restore(*self.setup.scope, self.setup.series,
                                                 self.original["proposal_id"]), draft)

    def test_changed_shopify_price_is_rejected_both_before_and_after_preview(self):
        self.setup.shop.price = "95.00"
        with self.assertRaisesRegex(ContractError, "değişti"):
            self.restore()
        self.setup.shop.price = "92.87"
        draft = self.restore()
        self.setup.shop.price = "96.00"
        with self.assertRaisesRegex(ContractError, "değişti"):
            self.setup.apply(draft)
        self.assertEqual(len(self.setup.shop.mutations), 1)

    def test_access_scope_and_newer_dispatch(self):
        actor, tenant, store = self.setup.scope
        with self.assertRaises(PermissionError):
            self.editor.price_history("reader", tenant, store, self.setup.series)
        self.editor.grant("reader", tenant, store)
        with self.assertRaises(PermissionError):
            self.editor.propose_restore("reader", tenant, store, self.setup.series,
                                        self.original["proposal_id"])
        newer = self.editor.propose_price(actor, tenant, store, self.setup.series,
                                          self.setup.inputs | {"target_pct": "25"})
        self.setup.apply(newer)
        self.setup.shop.price = "92.87"
        with self.assertRaisesRegex(ContractError, "daha yeni"):
            self.restore()
