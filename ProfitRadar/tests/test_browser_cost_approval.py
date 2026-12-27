from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from profitradar.live_revision_view import create_server
from . import test_finance_revisions


class BrowserApprovalTests(unittest.TestCase):
    def setUp(self):
        setup = test_finance_revisions.FinanceRevisionTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.service = setup.service
        server, self.url = create_server(self.service.database, *setup.scope, setup.series,
                                         enable_approvals=True)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.origin = "http://" + urlsplit(self.url).netloc
        self.payload = dict(event_id=setup.approval.event, variant_id="A",
                            new_cost=setup.approval.signal["new_cost"],
                            valid_from=setup.approval.effective.isoformat())

    def post(self, origin=None, **changes):
        request = Request(self.url + "approve", data=json.dumps(self.payload | changes).encode(),
                          headers={"Origin": self.origin if origin is None else origin,
                                   "Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except HTTPError as failure:
            with closing(failure):
                return failure.code, None

    def test_membership_alone_and_foreign_origin_are_denied(self):
        self.assertEqual(self.post()[0], 403)
        self.service.grant_cost_approval(*self.setup.scope)
        self.assertEqual(self.post(origin="http://unrelated.example")[0], 403)
        self.assertEqual(self.service.offers(*self.setup.scope, self.setup.series)[0]["status"], "pending")
        self.assertEqual(self.service.list_revisions(*self.setup.scope, self.setup.series), [1])

    def test_duplicate_and_automatic_revision(self):
        self.service.grant_cost_approval(*self.setup.scope)
        with urlopen(self.url + "offers", timeout=5) as response:
            self.assertEqual(json.load(response)["offers"][0]["event_id"], self.payload["event_id"])
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.post(), range(6)))
        self.assertEqual(results, [(200, {"revision": 2})] * 6)
        self.assertEqual(self.service.list_revisions(*self.setup.scope, self.setup.series), [1, 2])
        self.assertEqual(self.service.read_revision(*self.setup.scope, self.setup.series, 1), self.setup.initial)
        revised = self.service.read_revision(*self.setup.scope, self.setup.series, 2)
        self.assertEqual(revised["reports"][0]["expenses"] - self.setup.initial["reports"][0]["expenses"], 500)
        self.assertEqual(self.service.offers(*self.setup.scope, self.setup.series), [])
        self.assertEqual(self.post(valid_from="2099-01-01")[0], 409)

    def test_calculation_failure_rolls_back_approval(self):
        self.service.grant_cost_approval(*self.setup.scope)
        bad = self.setup.batch | {"batch_id": "no-active-cost"}
        # All orders still have a valid cost. The proposed day is outside the catalog.
        bad["cost_versions"] = [
            dict(row, valid_to="2090-01-01") if row["valid_to"] is None else row
            for row in bad["cost_versions"]
        ]
        self.service.start_series(*self.setup.scope, bad)
        with self.assertRaisesRegex(ValueError, "no_cost_interval"):
            self.service.approve_and_apply(*self.setup.scope, "no-active-cost", self.payload["event_id"],
                                           variant_id="A", new_cost=self.payload["new_cost"],
                                           valid_from="2091-01-01")
        self.assertEqual(self.service.offers(*self.setup.scope, "no-active-cost")[0]["status"], "pending")
        self.assertEqual(self.service.list_revisions(*self.setup.scope, "no-active-cost"), [1])
