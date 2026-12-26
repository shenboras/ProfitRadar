import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from license_manager.gui import Manager
from profitradar.licensing import verify


class DesktopTest(unittest.TestCase):
    def setUp(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        self.panel = Manager(root)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.assertEqual(self.panel.folder, Path.home() / "Nexvora Backups")
        self.panel.folder = self.base / "snapshots"
        self.create = self.enterContext(patch("license_manager.backups.create", return_value=self.base / "demo.dmg"))
        self.target = self.enterContext(patch("license_manager.gui.destination"))
        self.target.return_value = self.base / "key.pem"
        self.ask = self.enterContext(patch("license_manager.gui.messagebox.askyesno"))
        self.enterContext(patch("license_manager.gui.messagebox.showinfo"))
        with patch("license_manager.gui.simpledialog.askstring",
                   side_effect=["test-only-password"] * 2 + ["temporary-backup-pass"] * 2 + ["C1", "Shop"]):
            self.panel.open(True)
            self.panel.register()
        root.update()
        self.panel.reference.insert(0, "001")
        self.target.return_value = self.base / "sale.prlic"

    def test_cancel(self):
        self.ask.return_value = False
        self.panel.issue()
        self.assertFalse(self.panel.workspace.history())
        self.assertFalse(self.target.return_value.exists())

    def test_sale_and_restore(self):
        panel = self.panel
        self.ask.return_value = True
        panel.issue()
        data = self.target.return_value.read_bytes()
        self.target.return_value = self.base / "issuer.pub"
        panel.public()
        self.assertEqual(verify(data, self.target.return_value.read_bytes()).key, "license_active")
        panel.search.insert(0, "shop")
        panel.filter()
        panel.tree.selection_set("001")
        panel.select()
        self.assertEqual(panel.customer.get(), "C1 · Shop")
        self.target.return_value = self.base / "copy.prlic"
        panel.recover()
        self.assertEqual(data, self.target.return_value.read_bytes())
        self.assertEqual(len(panel.rows), 1)
        panel.lock()
        self.assertIsNone(panel.workspace)
        self.assertFalse(panel.rows)

    def test_automatic_and_retry(self):
        self.assertEqual(self.create.call_count, 1)
        self.create.side_effect = OSError("full")
        self.ask.return_value = True
        with patch("license_manager.gui.messagebox.showwarning") as warning:
            self.panel.issue()
            warning.assert_called_once()
        self.assertTrue(self.target.return_value.exists())
        self.assertEqual(len(self.panel.rows), 1)
        self.create.side_effect = None
        self.panel.backup()
        self.assertEqual(self.create.call_count, 3)
        self.panel.lock()
        self.assertIsNone(self.panel.backup_password)
        self.panel.history()
