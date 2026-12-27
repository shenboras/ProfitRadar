from contextlib import closing
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from profitradar.contracts import ContractError
from profitradar.live_revision_view import create_server
from profitradar.margin_simulator import simulate
from . import test_finance_revisions


class MarginSimulatorTests(unittest.TestCase):
    def setUp(self):
        setup = test_finance_revisions.FinanceRevisionTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        setup.approval.approve()
        self.revision = setup.service.apply_approval(*setup.scope, setup.series, setup.approval.event)
        self.scenario = dict(variant_id="A", currency="EUR", effective_on=setup.approval.effective.isoformat(),
                             shipping_cost="4", ads="3", other_cost="1", fixed_fee="2",
                             fee_pct="10", target_pct="20")

    def test_exact_minimum_with_rounded_fee(self):
        result = simulate(self.revision, self.scenario)
        self.assertEqual(result["unit_cost"], "5500")
        for row, expected, target in [(result["break_even"], 7223, 0), (result["target"], 9287, 20)]:
            price = int(row["price"])
            self.assertEqual(price, expected)
            for candidate, passes in ((price, True), (price - 1, False)):
                contribution = candidate - 6500 - ((candidate + 9) // 10)
                self.assertEqual(contribution * 100 >= candidate * target, passes)
            self.assertEqual(int(row["contribution"]), price - 6500 - ((price + 9) // 10))

    def test_reject_unapproved_cost_and_impossible_target(self):
        with self.assertRaisesRegex(ContractError, "onaylı SKU"):
            simulate(self.setup.initial, self.scenario)
        with self.assertRaisesRegex(ContractError, "onaylı SKU"):
            simulate(self.revision, self.scenario | {"effective_on": "2026-12-01"})
        with self.assertRaisesRegex(ContractError, "100"):
            simulate(self.revision, self.scenario | {"fee_pct": "80"})
        with self.assertRaises(ContractError):
            simulate(self.revision, self.scenario | {"ads": ""})

    def test_live_endpoint_is_scoped_and_read_only(self):
        setup = self.setup
        server, url = create_server(setup.service.database, *setup.scope, setup.series)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {"Content-Type": "application/json", "Origin": "http://" + urlsplit(url).netloc}
        payload = dict(self.scenario, revision=2)
        with urlopen(Request(url + "simulate", data=json.dumps(payload).encode(), headers=headers), timeout=3) as response:
            self.assertEqual(json.load(response)["target"]["price"], "9287")
        for code, request in [
            (403, Request(url + "simulate", data=b"{}", headers=headers | {"Origin": "http://elsewhere.example"})),
            (404, Request(url + "simulate", data=json.dumps(payload | {"revision": 99}).encode(), headers=headers)),
        ]:
            with self.assertRaises(HTTPError) as failure:
                urlopen(request, timeout=3)
            with closing(failure.exception) as error:
                self.assertEqual(error.code, code)
        self.assertEqual(setup.service.list_revisions(*setup.scope, setup.series), [1, 2])
