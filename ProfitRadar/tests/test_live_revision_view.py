from contextlib import closing
import json
import sqlite3
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from profitradar.live_revision_view import create_server
from . import test_finance_revisions


class LiveRevisionTests(unittest.TestCase):
    def setUp(self):
        setup = test_finance_revisions.FinanceRevisionTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        self.server, self.url = create_server(setup.service.database, *setup.scope, setup.series)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def read(self, target="data"):
        with urlopen(self.url + target, timeout=3) as response:
            return response.read().decode()

    def test_new_revision_without_new_html(self):
        self.assertIn('data-live="true"', self.read(""))
        self.assertEqual(list(json.loads(self.read())["revisions"]), ["1"])
        setup = self.setup
        setup.approval.approve()
        setup.service.apply_approval(*setup.scope, setup.series, setup.approval.event)
        revisions = json.loads(self.read())["revisions"]
        self.assertEqual(list(revisions), ["1", "2"])
        self.assertEqual(int(revisions["2"]["totals"]["EUR"]) - int(revisions["1"]["totals"]["EUR"]), -500)
        self.assertNotIn("orders", revisions["2"])

    def test_cross_tenant_path_and_host(self):
        setup = self.setup
        setup.service.grant("bob", "tenant-b", "shop")
        with self.assertRaises(PermissionError):
            create_server(setup.service.database, "bob", *setup.scope[1:], setup.series)
        with self.assertRaises(LookupError):
            create_server(setup.service.database, "bob", "tenant-b", "shop", setup.series)

        for request in (
            Request(self.url + "data?tenant=tenant-b"),
            Request(self.url + "data", headers={"Host": "other.example"}),
            Request(f"http://127.0.0.1:{self.server.server_port}/wrong/data"),
        ):
            with self.assertRaises(HTTPError) as failure:
                urlopen(request, timeout=3)
            with closing(failure.exception) as error:
                self.assertEqual(error.code, 404)

    def test_revocation_is_checked_on_every_read(self):
        setup = self.setup
        with closing(sqlite3.connect(setup.service.database)) as db, db:
            db.execute("DELETE FROM membership WHERE actor=?", (setup.scope[0],))
        for path in ("", "data"):
            with self.assertRaises(HTTPError) as failure:
                self.read(path)
            with closing(failure.exception) as error:
                self.assertEqual(error.code, 403)
