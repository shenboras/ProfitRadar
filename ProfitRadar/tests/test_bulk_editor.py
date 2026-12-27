from concurrent.futures import ThreadPoolExecutor
import unittest

from profitradar.bulk_editor import BulkEditor
from profitradar.contracts import ContractError
from . import test_price_spy


class BulkEditorTests(unittest.TestCase):
    def setUp(self):
        setup = test_price_spy.PriceSpyTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        setup.load(setup.row())
        self.setup = setup
        self.editor = BulkEditor(setup.database)
        self.scope = setup.scope
        self.series = setup.setup.setup.series
        self.inputs = dict(setup.setup.scenario, revision=2)
        self.editor.grant_price_editor(*self.scope)
        self.editor.seed_price(*self.scope, "A", "EUR", "8000")

    def propose(self):
        return self.editor.propose_price(*self.scope, self.series, self.inputs)

    def apply(self, proposal, **changes):
        fields = dict(confirmed=True, proposed_price=proposal["proposed_price"])
        return self.editor.apply_price(*self.scope, self.series, proposal["proposal_id"], **(fields | changes))

    def test_preview_apply_and_concurrent_retry(self):
        proposal = self.propose()
        self.assertEqual(proposal["current_price"], "8000")
        self.assertEqual(proposal["proposed_price"], "9287")
        self.assertEqual(proposal["competitors"][0]["price"], "8000")
        with self.assertRaisesRegex(ContractError, "açık onay"):
            self.apply(proposal, confirmed=False)
        with self.assertRaisesRegex(ContractError, "eşleşmiyor"):
            self.apply(proposal, proposed_price="1")
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.apply(proposal), range(8)))
        self.assertTrue(all(item == results[0] for item in results))
        self.assertEqual((results[0]["price"], results[0]["version"]), ("9287", 2))
        self.assertEqual(self.editor.list_revisions(*self.scope, self.series), [1, 2])

    def test_stale_catalog_and_old_revision(self):
        proposal = self.propose()
        self.editor.seed_price(*self.scope, "A", "EUR", "8100")
        with self.assertRaisesRegex(ContractError, "katalog fiyatı değişti"):
            self.apply(proposal)
        with self.assertRaisesRegex(ContractError, "en güncel"):
            self.editor.propose_price(*self.scope, self.series, self.inputs | {"revision": 1})
        self.assertEqual(self.propose()["current_price"], "8100")

    def test_membership_is_not_price_permission(self):
        proposal = self.propose()
        _, tenant, store = self.scope
        self.editor.grant("reader", tenant, store)
        with self.assertRaises(PermissionError):
            self.editor.propose_price("reader", tenant, store, self.series, self.inputs)
        with self.assertRaises(PermissionError):
            self.editor.apply_price("reader", tenant, store, self.series, proposal["proposal_id"],
                                    confirmed=True, proposed_price=proposal["proposed_price"])
        self.editor.grant_price_editor("reader", tenant, store)
        with self.assertRaises(LookupError):
            self.editor.apply_price("reader", tenant, store, self.series, proposal["proposal_id"],
                                    confirmed=True, proposed_price=proposal["proposed_price"])
