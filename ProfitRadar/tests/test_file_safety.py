import os
import unittest
from .paid import active_license
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from profitradar import license_store
from profitradar.export import save_reports
from profitradar.i18n import InputError
from profitradar.reader import load_orders
from profitradar.reports import calculate, examples


class FileSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())
        directory = self.enterContext(TemporaryDirectory())
        self.root = Path(directory)

    def test_early_target_check(self) -> None:
        target = self.root / "old.pdf"
        target.mkdir()
        result = calculate("standard", examples("standard"))
        with patch("profitradar.export.sections") as build:
            with self.assertRaises(InputError):
                save_reports(result, "standard", "tr",
                             {"xlsx": self.root / "test.xlsx", "pdf": target}, overwrite=True)
            build.assert_not_called()

    def test_symlink(self) -> None:
        source = self.root / "input.csv"
        source.write_text("original")
        target = self.root / "report.pdf"
        target.symlink_to(source)
        result = calculate("standard", examples("standard"))
        with self.assertRaises(InputError):
            save_reports(result, "standard", "en", {"pdf": target}, overwrite=True)
        self.assertEqual(source.read_text(), "original")
        self.assertTrue(target.is_symlink())

    def test_invalid_activation_no_directory(self) -> None:
        source = self.root / "invalid.prlic"
        source.write_bytes(bytes(8192))
        target = self.root / "user" / "license.prlic"
        with patch.object(license_store, "location", return_value=target):
            with self.assertRaises(InputError):
                license_store.activate(source)
        self.assertFalse(target.parent.exists())

    def test_special_file(self) -> None:
        with self.assertRaises(OSError):
            load_orders(Path(os.devnull))
        with self.assertRaises(OSError):
            license_store.read_license(Path(os.devnull))
