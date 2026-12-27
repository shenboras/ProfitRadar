from datetime import UTC, datetime, timedelta
import unittest

from profitradar.contracts import ContractError
from profitradar.margin_simulator import simulate
from profitradar.price_spy import HEADER, PriceSpy, compare_prices
from . import test_margin_simulator


class PriceSpyTests(unittest.TestCase):
    def setUp(self):
        setup = test_margin_simulator.MarginSimulatorTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.database = setup.setup.service.database
        self.scope = setup.setup.scope
        self.spy = PriceSpy(self.database)
        self.scenario = simulate(setup.revision, setup.scenario)
        self.effective = setup.scenario["effective_on"]
        self.observed = datetime.now(UTC) - timedelta(minutes=1)
        self.spy.set_source(*self.scope, "approved-feed", allowed=True)

    def row(self, *, source="approved-feed", competitor="Rakip A", variant="A", currency="EUR",
            price="80.00", stamp=None, basis="net_ex_tax_item"):
        observed = self.observed if stamp is None else stamp
        return (source, competitor, variant, currency, price, observed.isoformat(), basis, "feed-row")

    def load(self, *rows):
        data = "\n".join([",".join(HEADER), *(",".join(row) for row in rows)])
        return self.spy.import_csv(*self.scope, data.encode())

    def compare(self):
        return compare_prices(self.database, *self.scope, self.scenario, self.effective)

    def test_latest_matching_price_and_exact_differences(self):
        old = self.row(price="74.00", stamp=self.observed - timedelta(days=1))
        current = self.row()
        self.assertEqual(self.load(old, current, self.row(currency="USD"), self.row(variant="B")),
                         dict(created=4, repeated=0))
        self.assertEqual(self.load(current), dict(created=0, repeated=1))
        self.assertEqual(len(self.compare()), 1)
        row = self.compare()[0]
        self.assertEqual((row["price"], row["versus_break_even"], row["versus_target"]),
                         ("8000", "777", "-1287"))

    def test_disallowed_source_rolls_back_and_revocation_removes_observation(self):
        with self.assertRaisesRegex(PermissionError, "price_source_not_permitted"):
            self.load(self.row(), self.row(source="unknown"))
        self.assertEqual(self.compare(), [])
        self.load(self.row())
        self.spy.set_source(*self.scope, "approved-feed", allowed=False)
        self.assertEqual(self.compare(), [])
        with self.assertRaises(PermissionError):
            compare_prices(self.database, "bob", *self.scope[1:], self.scenario, self.effective)
        self.spy.grant("bob", "another", self.scope[2])
        self.assertEqual(compare_prices(self.database, "bob", "another", self.scope[2],
                                        self.scenario, self.effective), [])

    def test_stale_and_incompatible_price_basis(self):
        self.load(self.row(stamp=self.observed - timedelta(days=30)))
        self.assertTrue(self.compare()[0]["stale"])
        with self.assertRaisesRegex(ContractError, "price_basis"):
            self.load(self.row(basis="tax_included"))
        with self.assertRaisesRegex(ContractError, "future"):
            self.load(self.row(stamp=self.observed + timedelta(days=1)))
