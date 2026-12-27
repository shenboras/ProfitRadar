from copy import deepcopy
from datetime import timedelta
import unittest

from profitradar.contracts import ContractError, calculate_batch
from profitradar.supplier_catalog import recalculate_with_approval
from . import test_supplier_signals


class SupplierCatalogTests(unittest.TestCase):
    def setUp(self):
        setup = test_supplier_signals.SupplierSignalTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.batch = setup.batch | dict(zip(("tenant_id", "store_id"), setup.scope[1:]))
        self.effective = setup.effective.isoformat()
        self.service = setup.service
        self.service.receive(*setup.scope, setup.signal)

    def apply(self, batch=None, revision="batch-2"):
        return recalculate_with_approval(self.service, *self.setup.scope, self.setup.event,
                                         self.batch if batch is None else batch, revision_id=revision)

    def test_pending_and_cross_scope(self):
        with self.assertRaisesRegex(ContractError, "cost_not_approved"):
            self.apply()
        with self.assertRaises(PermissionError):
            self.apply(self.batch | {"tenant_id": "another"})

    def test_effective_day_and_replay(self):
        self.setup.approve()
        day_before = (self.setup.effective - timedelta(days=1)).isoformat()
        self.batch["orders"][0]["store_business_date"] = day_before
        # Use a non-refunded historical order to measure unchanged net COGS.
        row = deepcopy(self.batch["orders"][1])
        row.update(external_id="D", store_business_date=day_before)
        self.batch["orders"].append(row)
        self.batch["orders"][1]["store_business_date"] = self.effective
        original = deepcopy(self.batch)
        baseline = calculate_batch(original)
        revised, reports = self.apply()
        self.assertEqual(self.batch, original)
        self.assertEqual(revised["supersedes"], original["batch_id"])
        self.assertEqual(reports[0].contribution, baseline[0].contribution - 500)
        self.assertEqual(reports[1], baseline[1])
        self.assertEqual(self.apply(revised, "ignored"), (revised, reports))

    def test_preserves_scheduled_cost(self):
        self.setup.approve()
        next_day = (self.setup.effective + timedelta(days=1)).isoformat()
        scheduled = deepcopy(self.batch["cost_versions"][1])
        scheduled.update(valid_from=next_day, unit_cost={"currency": "EUR", "minor_units": "6000"})
        self.batch["cost_versions"][1]["valid_to"] = next_day
        self.batch["cost_versions"].append(scheduled)
        self.batch["orders"][1]["store_business_date"] = next_day
        revised, reports = self.apply()
        self.assertEqual(revised["cost_versions"][-1]["valid_to"], next_day)
        self.assertEqual(reports, calculate_batch(self.batch))

    def test_date_conflict_and_gap(self):
        self.setup.approve()
        self.batch["cost_versions"][1]["valid_from"] = self.effective
        with self.assertRaisesRegex(ContractError, "cost_start_conflict"):
            self.apply()
        self.batch["cost_versions"][1].update(valid_from="2026-12-02", valid_to=self.effective)
        with self.assertRaisesRegex(ContractError, "no_cost_interval"):
            self.apply()
