from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from profitradar.contracts import ContractError
from profitradar.live_revision_view import create_server
from profitradar.supplier_import import import_report
from . import test_finance_revisions


class SupplierImportTests(unittest.TestCase):
    def setUp(self):
        setup = test_finance_revisions.FinanceRevisionTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.service = setup.service
        self.scope = setup.scope
        fixtures = Path(__file__).parent / "fixtures"
        self.standard = (fixtures / "supplierguard_report.csv").read_bytes()
        self.excel = (fixtures / "supplierguard_report_excel_tr.csv").read_bytes()
        for index in range(1, 4):
            self.service.map_variant(*self.scope, "S1", f"{index:04}", f"V{index:03}")

    def load(self, content):
        return import_report(self.service, *self.scope, content, "2026-12-01")

    def test_repeated_rows_and_alternative_format(self):
        duplicate = self.standard + self.standard.splitlines(keepends=True)[1]
        self.assertEqual(self.load(duplicate), dict(created=3, repeated=1, unchanged=1))
        self.assertEqual(self.load(self.excel), dict(created=0, repeated=3, unchanged=1))
        self.assertEqual(self.load(self.standard), dict(created=0, repeated=3, unchanged=1))
        offers = [o for o in self.service.offers(*self.scope, self.setup.series) if o["supplier_id"] == "S1"]
        self.assertEqual(len(offers), 3)
        self.assertTrue(all(offer["status"] == "pending" for offer in offers))
        self.assertEqual(self.service.list_revisions(*self.scope, self.setup.series), [1])
        self.assertEqual({offer["supplier_sku"] for offer in offers}, {"0001", "0002", "0003"})

    def test_concurrent_imports(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(self.load, [self.standard, self.excel] * 3))
        self.assertEqual(sum(result["created"] for result in results), 3)

    def test_mismatch_rolls_back(self):
        with self.assertRaisesRegex(ContractError, "variant_mapping_mismatch"):
            self.load(self.standard.replace(b"V003,S1", b"OTHER,S1"))
        self.assertEqual(self.load(self.standard)["created"], 3)

    def test_browser_endpoint(self):
        server, url = create_server(self.service.database, *self.scope, self.setup.series,
                                    enable_approvals=True)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        headers = {"Content-Type": "text/csv", "X-Observed-On": "2026-12-01",
                   "Origin": "http://" + urlsplit(url).netloc}
        with self.assertRaises(HTTPError) as rejected:
            urlopen(Request(url + "import", data=self.standard,
                            headers=headers | {"Origin": "http://invalid.example"}), timeout=3)
        with closing(rejected.exception) as error:
            self.assertEqual(error.code, 403)
        for expected in (3, 0):
            with urlopen(Request(url + "import", data=self.standard, headers=headers), timeout=3) as response:
                self.assertEqual(json.load(response)["created"], expected)
        with urlopen(url + "offers", timeout=3) as response:
            self.assertEqual(len([row for row in json.load(response)["offers"]
                                  if row["supplier_id"] == "S1"]), 3)
