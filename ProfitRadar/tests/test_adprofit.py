from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from profitradar.adprofit import browser_campaigns, with_campaign_csv
from profitradar.contracts import ContractError
from profitradar.finance_revisions import FinanceRevisions
from . import test_supplier_catalog


class AdProfitTests(unittest.TestCase):
    def setUp(self):
        setup = test_supplier_catalog.SupplierCatalogTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.source = setup
        self.service = FinanceRevisions(setup.service.database)
        self.scope = setup.setup.scope
        self.event = setup.setup.event
        self.batch = setup.batch
        self.series = self.batch["batch_id"]
        order = self.batch["orders"][1]
        order["store_business_date"] = setup.effective
        self.batch["orders"].append(deepcopy(order) | {"external_id": "D"})
        order["lines"].extend([
            dict(external_id="L2", variant_id="A", quantity=2),
            dict(external_id="L3", variant_id="BAG", quantity=1),
        ])
        self.batch["cost_versions"].append(dict(
            variant_id="BAG", currency="EUR", valid_from="2026-12-01", valid_to=None,
            unit_cost=dict(currency="EUR", minor_units="2000"),
        ))
        temp = Path(self.enterContext(TemporaryDirectory()))
        path = temp / "campaigns.csv"
        path.write_text("order_id,channel,campaign\nA,Search,Historical\nB,Search,Winter\nC,Social,US\n")
        self.batch = with_campaign_csv(self.batch, path)

    def test_order_count_and_contribution_reconcile(self):
        before = self.service.start_series(*self.scope, self.batch)
        self.source.setup.approve()
        after = self.service.apply_approval(*self.scope, self.series, self.event)
        reopened = FinanceRevisions(self.service.database)
        self.assertEqual(before, reopened.read_revision(*self.scope, self.series, 1))
        for snapshot in (before, after):
            for report in snapshot["reports"]:
                groups = snapshot["campaigns"][report["currency"]]
                self.assertEqual(sum(group["count"] for group in groups), report["count"])
                self.assertEqual(sum(group["contribution"] for group in groups),
                                 report["net_sales"] - report["expenses"])
        old = {tuple(row["campaign"]) if row["campaign"] else None: row
               for row in before["campaigns"]["EUR"]}
        new = {tuple(row["campaign"]) if row["campaign"] else None: row
               for row in after["campaigns"]["EUR"]}
        self.assertEqual(new["Search", "Winter"]["count"], 1)
        self.assertEqual(new["Search", "Winter"]["contribution"] - old["Search", "Winter"]["contribution"], -1500)
        self.assertEqual(new[None]["contribution"] - old[None]["contribution"], -500)
        self.assertEqual(new["Search", "Historical"], old["Search", "Historical"])
        self.assertEqual(after["campaigns"]["USD"], before["campaigns"]["USD"])

    def test_invalid_campaign_rows_do_not_publish(self):
        for order_id in ("B", "unknown"):
            duplicate = dict(order_id=order_id, channel="Social", campaign="Duplicate")
            batch = self.batch | {"campaign_assignments": self.batch["campaign_assignments"] + [duplicate]}
            with self.assertRaisesRegex(ContractError, "unknown or duplicate"):
                self.service.start_series(*self.scope, batch)
            self.assertEqual(self.service.list_revisions(*self.scope, self.series), [])

    def test_legacy_unassigned(self):
        self.batch.pop("campaign_assignments")
        snapshot = self.service.start_series(*self.scope, self.batch)
        self.assertNotIn("campaigns", snapshot)
        self.assertEqual(browser_campaigns(snapshot), [
            dict(currency=report["currency"], campaign=None,
                 contribution=str(report["net_sales"] - report["expenses"]))
            for report in snapshot["reports"]
        ])
