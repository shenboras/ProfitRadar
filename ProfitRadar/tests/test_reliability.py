import unittest
from dataclasses import replace
from profitradar.reconcile import load_controls, reconcile
from profitradar.reports import calculate, examples
from .paid import active_license
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.costs import load_catalog, load_expenses
from profitradar.shopify import build_orders, load_purchases
from .test_costs import EXAMPLES


class ReliabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = Path(self.enterContext(TemporaryDirectory())) / "input.csv"
        self.catalog = load_catalog(EXAMPLES / "sku_costs.csv")

    def test_history(self) -> None:
        data = ("sku,currency,unit_cost,valid_from\nMUG,EUR,17,2026-12-02\n"
                "MUG,EUR,12,2026-11-01\nBAG,EUR,20,2026-11-01\nMUG,USD,14,2026-11-01\n")
        self.path.write_text(data)
        rows = load_purchases(EXAMPLES / "products.csv", load_catalog(self.path), include_items=True)
        self.assertEqual([p.product_cost for p in rows], [4400, 1700, 1400])
        for invalid in [data + "MUG,EUR,99,2026-12-02", data.replace("11-01", "02-30"),
                        data.replace("11-01", "12-03"), data.replace("2026-11-01", "")]:
            self.path.write_text(invalid)
            with self.assertRaises(ValueError):
                load_purchases(EXAMPLES / "shopify.csv", load_catalog(self.path))

    def test_adjustments(self) -> None:
        orders = load_purchases(EXAMPLES / "shopify.csv", self.catalog)
        costs = load_expenses(EXAMPLES / "expenses.csv")
        for key, changes in [("#101", dict(recovered_cost=6000)),
                             ("#102", dict(refund=1)), ("#102", dict(refund_tax=399))]:
            with self.assertRaises(ValueError):
                build_orders(orders, {**costs, key: replace(costs[key], **changes)})
        orders[1].refunded = 1200
        costs["#102"] = replace(costs["#102"], refund=1000, recovered_cost=0)
        with self.assertRaisesRegex(ValueError, "refund_tax"):
            build_orders(orders, costs)
        costs["#102"] = replace(costs["#102"], refund_tax=200)
        self.assertEqual(build_orders(orders, costs)[1].net_sales, 1000)

    def test_source_fields(self) -> None:
        header, first, *_ = (EXAMPLES / "shopify.csv").read_text().splitlines()
        repeat = "#101,,,,,,MUG,2,,"
        for rows in [[header, first, repeat], [header+",Lineitem id", first+",1", repeat+",1"],
                     [header+",sales_basis", first+",tax_inclusive"],
                     [header, first.replace(",10,20", ",-1,20")]]:
            self.path.write_text("\n".join(rows))
            with self.assertRaises(ValueError):
                load_purchases(self.path, self.catalog)
        self.path.write_text("\n".join([header+",Lineitem id", first+",1", repeat+",2"]))
        self.assertEqual(load_purchases(self.path, self.catalog)[0].product_cost, 5000)

    def test_gross_controls_after_recovery(self) -> None:
        self.enterContext(active_license())
        controls = load_controls(EXAMPLES / "control_shopify.csv")
        controls["EUR"]["product_cost"] -= 1250
        controls["EUR"]["ads"] += 1
        for mode in ("full", "shopify_ads", "products"):
            diffs = reconcile(calculate(mode, examples(mode)), mode, controls)
            self.assertEqual({d.field for d in diffs}, {"ads", "product_cost"})
            self.assertEqual(next(d.actual for d in diffs if d.field == "product_cost"), 5750)

    def test_partial_tax_file(self) -> None:
        self.path.write_text("order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost,refund_tax\n"
                             "A,EUR,0,0,0,0,10,0,2.00\n")
        self.assertEqual(load_expenses(self.path)["A"].refund_tax, 200)

    def test_invalid_optional_price(self) -> None:
        self.path.write_text((EXAMPLES / "products.csv").read_text().replace(",33\n", ",bad\n"))
        rows = load_purchases(self.path, self.catalog, optional_price=True)
        self.assertFalse(rows[0].prices_complete)
        self.assertTrue(rows[1].prices_complete)
