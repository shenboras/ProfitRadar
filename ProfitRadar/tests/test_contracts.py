import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.contracts import ContractError, calculate_batch
from profitradar.costs import load_catalog, load_expenses
from profitradar.engine import summarize
from profitradar.shopify import build_orders, load_purchases


class ContractTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "fixtures" / "finance_batch_v1.json"
        self.batch = json.loads(path.read_text(encoding="utf-8"))

    def test_csv_parity(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "shop.csv").write_text(
                "Name,Created at,Currency,Subtotal,Shipping,Refunded Amount,Lineitem sku,Lineitem quantity,Taxes\n"
                "A,2026-12-01,EUR,100,0,120,A,1,20\n"
                "B,2026-12-02,EUR,100,0,24,A,1,20\n"
                "C,2026-12-02,USD,100,0,0,A,1,0\n")
            (root / "catalog.csv").write_text(
                "sku,currency,unit_cost,valid_from\nA,EUR,40,2026-12-01\n"
                "A,EUR,50,2026-12-02\nA,USD,30,2026-12-01\n")
            (root / "costs.csv").write_text(
                "order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost,refund_tax\n"
                "A,EUR,1,0,0,0,100,40,20\nB,EUR,1,0,0,0,20,0,4\nC,USD,1,0,0,0,0,0,0\n")
            purchases = load_purchases(root / "shop.csv", load_catalog(root / "catalog.csv"))
            expected = summarize(build_orders(purchases, load_expenses(root / "costs.csv")))
        actual = calculate_batch(self.batch)
        self.assertEqual(actual, expected)
        self.assertEqual({r.currency: r.contribution for r in actual}, {"EUR": 2800, "USD": 6900})
        self.assertEqual(calculate_batch(self.batch), actual)

    def test_missing_expense(self):
        del self.batch["orders"][0]["expenses"]["ads"]
        with self.assertRaisesRegex(ContractError, r"expenses\.ads: missing"):
            calculate_batch(self.batch)

    def test_wrong_currency(self):
        self.batch["orders"][0]["sales"]["currency"] = "USD"
        with self.assertRaisesRegex(ContractError, "sales.currency"):
            calculate_batch(self.batch)

    def test_cost_gap(self):
        self.batch["cost_versions"][0]["valid_from"] = "2025-01-01"
        self.batch["cost_versions"][0]["valid_to"] = "2026-12-01"
        with self.assertRaisesRegex(ContractError, "no effective cost"):
            calculate_batch(self.batch)

    def test_cost_overlap(self):
        self.batch["cost_versions"][0]["valid_to"] = None
        with self.assertRaisesRegex(ContractError, "overlapping"):
            calculate_batch(self.batch)

    def test_duplicate_order(self):
        self.batch["orders"].append(self.batch["orders"][0])
        with self.assertRaisesRegex(ContractError, "duplicate order"):
            calculate_batch(self.batch)

    def test_version(self):
        self.batch["schema_version"] = True
        with self.assertRaisesRegex(ContractError, "unsupported version"):
            calculate_batch(self.batch)
