import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from license_manager.service import Workspace, save
from profitradar.licensing import verify
from tools.issuer import create_key
from tools.sales import generate


class ManagerTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.key = Path(folder.name) / "test.pem"
        self.password = b"temporary-test-password"
        create_key(self.key, self.password)
        self.workspace = Workspace(self.key, self.password, initialize=True)
        self.workspace.register("A", "Mağaza")
        self.day = date(2026, 1, 1)

    def test_lifecycle(self):
        w = self.workspace
        for plan, amount, offer in [('trial',0,'trial'), ('pro',49,'launch'), ('pro',79,'renewal')]:
            license = w.preview("A", plan, self.day)
            self.assertEqual(license.offer, offer)
            data = w.issue("A", offer, plan, license, amount)
            self.assertEqual(verify(data, w.public, self.day).license, license)
            self.assertEqual(w.recover(offer), data)
        self.assertEqual(license.end, date(2027, 12, 31))
        self.assertEqual(sum(row['amount'] for row in w.history()), 128)

    def test_legacy_and_backup(self):
        w = self.workspace
        data = generate(w.key, w.path, 'B','old','Shop','pilot',self.day,0)[1]
        copy = self.key.with_name('copy.pem')
        save(copy, self.key.read_bytes())
        w.backup(copy.with_suffix('.sales.sqlite3'))
        restored = Workspace(copy, self.password)
        self.assertEqual(restored.customers(), {'A':'Mağaza','B':'Shop'})
        self.assertEqual(restored.recover('old'), data)
        with self.assertRaises(FileExistsError):
            w.backup(restored.path)

    def test_guardrails(self):
        w = self.workspace
        with self.assertRaises(ValueError):
            Workspace(self.key, b'wrong')
        with self.assertRaises(ValueError):
            w.register('A','Another')
        first = w.preview('A','pro',self.day)
        with self.assertRaises(ValueError):
            w.issue('A','ref','pro',first,79)
        w.issue('A','ref','pro',first,49)
        with self.assertRaises(ValueError):
            w.issue('A','new','pro',first,49)
        with w.connect() as db:
            db.execute("UPDATE sales SET signed=x'00'")
        with self.assertRaises(ValueError):
            w.recover('ref')
        self.assertEqual(len(w.history()),1)
