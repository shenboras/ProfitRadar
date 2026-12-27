from contextlib import closing
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from profitradar.live_revision_view import create_server
from . import test_supplier_import


class SkuMappingViewTests(unittest.TestCase):
    def setUp(self):
        setup = test_supplier_import.SupplierImportTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        service = setup.service
        service.unmap_variant(*setup.scope, "S1", "0001", "V001")
        service.map_variant(*setup.scope, "S1", "0002", "OTHER")
        server, self.url = create_server(service.database, *setup.scope, setup.setup.series,
                                         enable_approvals=True)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def post(self, path, payload, content_type):
        headers = {"Content-Type": content_type, "Origin": "http://" + urlsplit(self.url).netloc,
                   "X-Observed-On": "2026-12-01"}
        request = Request(self.url + path, data=payload, headers=headers)
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with closing(error):
                data = error.read()
                return error.code, json.loads(data) if error.headers.get_content_type() == "application/json" else data

    def update(self, issue):
        payload = {key: issue[key] for key in ("supplier_id", "supplier_sku", "candidates")}
        payload["variant_id"] = issue["reported_variant"]
        return self.post("mapping", json.dumps(payload).encode(), "application/json")[0]

    def test_missing_and_ambiguous_then_retry(self):
        service, scope = self.setup.service, self.setup.scope
        initial = service.offers(*scope, self.setup.setup.series)
        status, result = self.post("import", self.setup.standard, "text/csv")
        self.assertEqual(status, 409)
        issues = result["issues"]
        self.assertEqual([(row["line"], row["reason"], row["candidates"]) for row in issues],
                         [(2, "missing_mapping", []), (3, "ambiguous_mapping", ["OTHER", "V002"])])
        self.assertEqual(service.offers(*scope, self.setup.setup.series), initial)
        self.assertEqual(self.update(issues[0]), 403)
        service.grant_cost_approval(*scope)
        for issue in issues:
            self.assertEqual(self.update(issue), 200)
        self.assertEqual(self.update(issues[0]), 409)
        self.assertEqual(self.post("import", self.setup.standard, "text/csv"),
                         (200, dict(created=3, repeated=0, unchanged=1)))
        self.assertEqual(self.post("import", self.setup.standard, "text/csv"),
                         (200, dict(created=0, repeated=3, unchanged=1)))
        with urlopen(self.url + "mappings", timeout=3) as response:
            mappings = json.load(response)["mappings"]
        self.assertIn(dict(supplier_id="S1", supplier_sku="0002", candidates=["V002"]), mappings)

    def test_scope_and_removal(self):
        service, scope = self.setup.service, self.setup.scope
        service.grant_cost_approval(*scope)
        service.grant("bob", "other", scope[2])
        service.grant_cost_approval("bob", "other", scope[2])
        service.map_variant("bob", "other", scope[2], "S1", "0002", "ISOLATED")
        payload = dict(supplier_id="S1", supplier_sku="0002", candidates=["OTHER", "V002"],
                       variant_id=None, tenant="other")
        self.assertEqual(self.post("mapping", json.dumps(payload).encode(), "application/json")[0], 200)
        self.assertFalse(any(row["supplier_sku"] == "0002" for row in service.sku_mappings(*scope)))
        self.assertEqual(service.sku_mappings("bob", "other", scope[2])[0]["candidates"], ["ISOLATED"])
