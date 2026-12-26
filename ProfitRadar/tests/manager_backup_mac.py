import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from license_manager.backups import create, history, restore
from license_manager.service import Workspace
from tools.issuer import create_key


class BackupTest(unittest.TestCase):
    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            key = root / 'demo.pem'
            secret = b'test-only-secret'
            password = b'test-backup-only-123'
            create_key(key, secret)
            w = Workspace(key, secret, initialize=True)
            w.register('C1', 'Demo')
            term = w.preview('C1', 'pro', date.today())
            data = w.issue('C1', 'sale1', 'pro', term, 49)
            image = create(w, password, root / 'history')
            self.assertEqual(history(image.parent), [image])
            w.register('C2', 'Later')
            with self.assertRaises(ValueError):
                restore(image, b'incorrect', secret, root)
            with self.assertRaises(ValueError):
                restore(image, password, secret, root, bytes(32))
            self.assertFalse(list(root.glob('Nexvora-Recovery-*')))
            folder = restore(image, password, secret, root, w.public)
            copy = Workspace(folder / 'issuer.pem', secret)
            self.assertEqual(copy.recover('sale1'), data)
            self.assertEqual(len(copy.customers()), 1)
            self.assertEqual(len(w.customers()), 2)
            image.write_bytes(b'broken')
            with self.assertRaisesRegex(ValueError, 'bütünlük'):
                restore(image, password, secret, root)
