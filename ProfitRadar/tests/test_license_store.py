import unittest
from datetime import UTC, date, datetime
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from profitradar import license_store as store
from profitradar.i18n import InputError
from profitradar.licensing import License


@unittest.skipUnless(find_spec("cryptography"), "cryptography")
class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        from tools.issuer import create_key, issue, unlock

        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.source = root / "test.prlic"
        self.public = root / "test.pub"
        self.enterContext(patch.object(store, "PUBLIC_KEY", self.public))
        self.enterContext(patch.object(store, "location", return_value=root / "user" / "license.prlic"))
        self.private = root / "private.pem"
        password = b"temporary test password"
        create_key(self.private, password)
        key = unlock(self.private, password)
        self.public.write_bytes(key.public_key().public_bytes_raw())
        self.source.write_bytes(issue(key, License("Örnek", date.min, date.max)))

    def test_activation_and_removal(self) -> None:
        self.assertEqual(store.current().key, "license_free")
        store.activate(self.source)
        self.assertEqual(store.require_owner(), "Örnek")
        store.remove()
        self.assertTrue(self.source.exists())
        with self.assertRaises(InputError):
            store.require_owner()

    def test_failed_renewal(self) -> None:
        store.activate(self.source)
        self.source.write_bytes(b"broken")
        with self.assertRaises(InputError):
            store.activate(self.source)
        self.assertEqual(store.require_owner(), "Örnek")

    def test_missing_key(self) -> None:
        self.public.unlink()
        with self.assertRaises(InputError):
            store.activate(self.source)
        self.assertFalse(store.location().exists())

    def test_private_key(self) -> None:
        from tools.issuer import unlock

        self.assertEqual(self.private.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            unlock(self.private, b"incorrect")

    def test_cli(self) -> None:
        from contextlib import redirect_stdout
        from io import StringIO
        from profitradar.license_cli import main

        for args, expected in [(["activate", str(self.source)], "Pro etkin"),
                               (["--lang", "bg", "status"], "Активен Pro"),
                               (["--lang", "en", "remove"], "Standard")]:
            with patch("sys.argv", ["license", *args]), redirect_stdout(StringIO()) as output:
                self.assertEqual(main(), 0)
                self.assertIn(expected, output.getvalue())

    def test_pro_gate(self) -> None:
        from profitradar.export import save_reports
        from profitradar.reports import calculate, examples

        path = self.source.with_suffix(".xlsx")
        result = calculate("standard", examples("standard"))
        with self.assertRaises(InputError):
            save_reports(result, "standard", "tr", {"xlsx": path}, branded=True)
        self.assertFalse(path.exists())

    @unittest.skipUnless(all(find_spec(pkg) for pkg in ("pdfplumber", "openpyxl", "reportlab")), "exports")
    def test_branded_exports(self) -> None:
        import pdfplumber
        from openpyxl import load_workbook
        from profitradar.export import save_reports
        from profitradar.reports import calculate, examples

        store.activate(self.source)
        paths = {k: self.source.with_suffix("." + k) for k in ("xlsx", "pdf")}
        result = calculate("products", examples("products"))
        for branded in (True, False):
            save_reports(result, "products", "en", paths, branded=branded, overwrite=True)
            book = load_workbook(paths["xlsx"])
            for sheet in book:
                self.assertEqual("Örnek" in sheet["A2"].value, branded)
            book.close()
            with pdfplumber.open(paths["pdf"]) as pdf:
                for page in pdf.pages:
                    self.assertEqual("Örnek" in page.extract_text(), branded)

    def test_issuer_workflow(self) -> None:
        from tools.issuer import main

        private = self.private.with_name("issuer.pem")
        public = self.public.with_name("issuer.pub")
        signed = self.source.with_name("renewed.prlic")
        store.activate(self.source)
        with patch("tools.issuer.getpass", return_value="temporary test password"):
            for args in [["init"], ["public", "--out", str(public)],
                         ["issue", "--owner", "Renewed", "--start", datetime.now(UTC).date().isoformat(),
                          "--customer", "C1", "--reference", "R1", "--plan", "pro", "--paid-eur", "49", "--out", str(signed)]]:
                with patch("sys.argv", ["issuer", "--key", str(private), *args]):
                    main()
        with self.assertRaises(InputError):
            store.activate(signed)
        self.assertEqual(store.require_owner(), "Örnek")
        with patch.object(store, "PUBLIC_KEY", public):
            store.activate(signed)
            self.assertEqual(store.require_owner(), "Renewed")

    def test_renewal(self) -> None:
        from tools.issuer import issue, unlock

        store.activate(self.source)
        key = unlock(self.private, b"temporary test password")
        self.source.write_bytes(issue(key, License("Renewed", date.min, date.max)))
        store.activate(self.source)
        self.assertEqual(store.require_owner(), "Renewed")
