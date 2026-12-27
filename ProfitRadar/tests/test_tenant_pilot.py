from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from profitradar.reader import HEADER
from profitradar.tenant_pilot import TenantPilot


def csv(sales=100, fees="2"):
    return (",".join(HEADER) + f"\nA,2026-01-01,EUR,{sales},0,0,40,1,{fees},0,0\n").encode()


class TenantPilotTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.pilot = TenantPilot(folder / "pilot.sqlite")
        self.a = ("alice", "tenant-a", "shop")
        self.b = ("bob", "tenant-b", "shop")
        self.pilot.grant(*self.a)
        self.pilot.grant(*self.b)

    def test_cross_tenant_and_store_access(self):
        job = self.pilot.submit(*self.a, csv())
        self.pilot.run(*self.a, job)
        self.pilot.grant("alice", "tenant-a", "other")
        for scope in (("bob", "tenant-a", "shop"), ("alice", "tenant-a", "missing")):
            for call, args in ((self.pilot.job, (job,)), (self.pilot.file, (job,)),
                               (self.pilot.run, (job,)), (self.pilot.report, ()),
                               (self.pilot.submit, (csv(),))):
                with self.subTest(scope=scope, operation=call.__name__), self.assertRaises(PermissionError):
                    call(*scope, *args)
        for scope in (self.b, ("alice", "tenant-a", "other")):
            self.assertIsNone(self.pilot.report(*scope))
            for call in (self.pilot.job, self.pilot.file, self.pilot.run):
                with self.assertRaises(LookupError):
                    call(*scope, job)
        self.assertNotEqual(self.pilot.submit(*self.b, csv()), job)

    def test_concurrent_replay_and_restart(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = list(pool.map(lambda _: self.pilot.submit(*self.a, csv()), range(8)))
            self.assertEqual(len(set(jobs)), 1)
            states = list(pool.map(lambda j: self.pilot.run(*self.a, j), jobs))
        self.assertEqual(states, ["succeeded"] * 8)
        reopened = TenantPilot(self.pilot.database)
        self.assertEqual(reopened.submit(*self.a, csv()), jobs[0])
        report = reopened.report(*self.a)
        self.assertEqual(report, {"job_id": jobs[0], "totals": [
            dict(currency="EUR", count=1, net_sales="10000", expenses="4300", contribution="5700")
        ]})
        self.assertEqual(reopened.file(*self.a, jobs[0]), csv())

    def test_invalid_upload_preserves_report(self):
        previous = self.pilot.submit(*self.a, csv())
        self.pilot.run(*self.a, previous)
        baseline = self.pilot.report(*self.a)
        for invalid in (csv(fees=""), b"\xff"):
            job = self.pilot.submit(*self.a, invalid)
            self.assertEqual(self.pilot.job(*self.a, job)["state"], "pending")
            self.assertEqual(self.pilot.run(*self.a, job), "failed")
            self.assertTrue(self.pilot.job(*self.a, job)["error"])
            self.assertEqual(self.pilot.submit(*self.a, invalid), job)
            self.assertEqual(self.pilot.report(*self.a), baseline)

    def test_late_job_cannot_replace_newer_report(self):
        first = self.pilot.submit(*self.a, csv())
        second = self.pilot.submit(*self.a, csv(sales=80))
        self.pilot.run(*self.a, second)
        self.pilot.run(*self.a, first)
        self.assertEqual(self.pilot.report(*self.a)["job_id"], second)
        self.assertEqual(self.pilot.submit(*self.a, csv()), first)
        self.assertEqual(self.pilot.report(*self.a)["job_id"], second)
