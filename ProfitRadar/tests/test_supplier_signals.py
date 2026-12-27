from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from profitradar.contracts import ContractError, calculate_batch
from profitradar.supplier_signals import SupplierSignals


class SupplierSignalTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.service = SupplierSignals(folder / "pilot.sqlite")
        self.scope = ("alice", "tenant-a", "shop")
        self.service.grant(*self.scope)
        fixtures = Path(__file__).parent / "fixtures"
        self.signal = json.loads((fixtures / "supplier_signal_v1.json").read_text())
        self.batch = json.loads((fixtures / "finance_batch_v1.json").read_text())
        self.today = datetime.now(UTC).date()
        self.effective = max(self.today, datetime.fromisoformat("2026-12-03").date()) + timedelta(days=2)
        self.event = self.signal["event_id"]
        self.service.map_variant(*self.scope, "vendor", "SUP-A", "A")

    def approve(self, **changes):
        options = dict(variant_id="A", new_cost=self.signal["new_cost"],
                       valid_from=self.effective.isoformat())
        return self.service.approve(*self.scope, self.event, **(options | changes))

    def test_ambiguous_mapping(self):
        self.service.map_variant(*self.scope, "vendor", "SUP-A", "B")
        with self.assertRaisesRegex(ContractError, "ambiguous_mapping"):
            self.service.receive(*self.scope, self.signal)
        self.service.unmap_variant(*self.scope, "vendor", "SUP-A", "B")
        self.assertEqual(self.service.receive(*self.scope, self.signal)["variant_id"], "A")
        self.service.map_variant(*self.scope, "vendor", "SUP-A", "B")
        with self.assertRaisesRegex(ContractError, "ambiguous_mapping"):
            self.approve()

    def test_pending_and_explicit_approval(self):
        baseline = calculate_batch(self.batch)
        pending = self.service.receive(*self.scope, self.signal)
        self.assertEqual(pending["status"], "pending")
        self.assertEqual(pending["estimated_unit_contribution_change"]["minor_units"], "-500")
        with self.assertRaisesRegex(ContractError, "cost_not_approved"):
            self.service.approved_cost(*self.scope, self.event)
        with self.assertRaisesRegex(ContractError, "approval_mismatch"):
            self.approve(variant_id="B")
        with self.assertRaisesRegex(ContractError, "retroactive"):
            self.approve(valid_from="2020-01-01")
        self.assertEqual(calculate_batch(self.batch), baseline)
        approved = self.approve()
        self.assertEqual(self.approve(), approved)
        self.assertEqual(approved["approved_by"], "alice")
        version = self.service.approved_cost(*self.scope, self.event)
        self.batch["cost_versions"][1]["valid_to"] = version["valid_from"]
        self.batch["cost_versions"].append(version)
        self.assertEqual(calculate_batch(self.batch), baseline)
        self.batch["orders"][1]["store_business_date"] = version["valid_from"]
        reports = calculate_batch(self.batch)
        self.assertEqual(reports[0].contribution, baseline[0].contribution - 500)

    def test_retry_and_conflict(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            proposals = list(pool.map(
                lambda _: self.service.receive(*self.scope, self.signal), range(8)))
        self.assertTrue(all(proposal == proposals[0] for proposal in proposals))
        approved = self.approve()
        self.assertEqual(self.service.receive(*self.scope, self.signal), approved)
        conflict = self.signal | {"source_ref": "other"}
        with self.assertRaisesRegex(ContractError, "conflicting_signal"):
            self.service.receive(*self.scope, conflict)

    def test_cross_tenant_access(self):
        self.service.receive(*self.scope, self.signal)
        self.approve()
        with self.assertRaises(PermissionError):
            self.service.approved_cost("bob", "tenant-a", "shop", self.event)
        self.service.grant("bob", "tenant-b", "shop")
        with self.assertRaises(LookupError):
            self.service.approved_cost("bob", "tenant-b", "shop", self.event)
