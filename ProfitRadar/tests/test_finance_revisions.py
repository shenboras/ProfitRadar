from concurrent.futures import ThreadPoolExecutor
import unittest

from profitradar.contracts import ContractError
from profitradar.finance_revisions import FinanceRevisions
from . import test_supplier_catalog


class FinanceRevisionTests(unittest.TestCase):
    def setUp(self):
        setup = test_supplier_catalog.SupplierCatalogTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.approval = setup.setup
        self.service = FinanceRevisions(setup.service.database)
        self.scope = self.approval.scope
        self.batch = setup.batch
        self.batch["orders"][1]["store_business_date"] = setup.effective
        self.series = self.batch["batch_id"]
        self.initial = self.service.start_series(*self.scope, self.batch)

    def test_concurrent_replay_and_reopen(self):
        self.approval.approve()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.service.apply_approval(
                *self.scope, self.series, self.approval.event), range(8)))
        self.assertTrue(all(result == results[0] for result in results))
        reopened = FinanceRevisions(self.service.database)
        self.assertEqual(reopened.list_revisions(*self.scope, self.series), [1, 2])
        self.assertEqual(reopened.read_revision(*self.scope, self.series, 1), self.initial)
        current = reopened.read_revision(*self.scope, self.series, 2)
        self.assertEqual(current, results[0])
        self.assertEqual(reopened.apply_approval(*self.scope, self.series, self.approval.event), current)
        self.assertEqual(current["reports"][0]["net_sales"], self.initial["reports"][0]["net_sales"])
        self.assertEqual(current["reports"][0]["expenses"] - self.initial["reports"][0]["expenses"], 500)
        self.assertEqual(len(current["batch"]["cost_versions"]), len(self.initial["batch"]["cost_versions"]) + 1)

    def test_failed_approval_preserves_initial(self):
        with self.assertRaisesRegex(ContractError, "cost_not_approved"):
            self.service.apply_approval(*self.scope, self.series, self.approval.event)
        self.assertEqual(self.service.list_revisions(*self.scope, self.series), [1])
        self.assertEqual(self.service.read_revision(*self.scope, self.series, 1), self.initial)

    def test_scope_and_conflicting_initial(self):
        with self.assertRaises(PermissionError):
            self.service.read_revision("bob", *self.scope[1:], self.series, 1)
        altered = self.batch | {"note": "different"}
        with self.assertRaisesRegex(ContractError, "finance_series_conflict"):
            self.service.start_series(*self.scope, altered)
        self.assertEqual(self.service.start_series(*self.scope, self.batch), self.initial)
