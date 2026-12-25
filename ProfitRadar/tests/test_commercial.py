import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from profitradar import DISPLAY_VERSION, distribution
from tools import commercial


class CommercialTests(unittest.TestCase):
    def test_local_channel(self) -> None:
        self.assertEqual(DISPLAY_VERSION, "1.0.0")
        self.assertEqual(distribution(), "local")

    def test_approvals(self) -> None:
        with TemporaryDirectory() as folder:
            file = Path(folder) / "approvals.json"
            data = {"version": DISPLAY_VERSION, **dict.fromkeys(commercial.APPROVALS, True)}
            file.write_text(json.dumps(data))
            commercial.check_approvals(file)
            for field in data:
                file.write_text(json.dumps({**data, field: "true"}))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    commercial.check_approvals(file)

    def test_unsigned_and_wrong_identity(self) -> None:
        with patch.object(commercial, "validate"), patch("subprocess.check_output") as info:
            for value in ["Signature=adhoc", "Authority=Other\nTimestamp=now\nruntime",
                          "Authority=Example\nruntime"]:
                info.return_value = value
                with self.assertRaises(ValueError):
                    commercial.verify_signed(Path("test.app"), "Example")
            info.return_value = "Authority=Example\nTimestamp=now\nflags=0x10000(runtime)"
            commercial.verify_signed(Path("test.app"), "Example")

    def test_notary_response(self) -> None:
        with patch("subprocess.check_output") as response:
            for state in ("Invalid", "Rejected", "In Progress", ""):
                response.return_value = json.dumps({"status": state, "id": "demo"})
                with self.assertRaises(ValueError):
                    commercial.submit(Path("test.zip"), "profile")
            response.return_value = '{"status":"Accepted","id":"demo"}'
            self.assertEqual(commercial.submit(Path("test.zip"), "profile"), "demo")

    def test_explicit_upload_only(self) -> None:
        base = ["commercial", "--identity", "example", "--test-license", "file",
                "--approvals", "approvals.json"]
        with patch.object(commercial, "preflight", return_value=b"sample"), \
             patch.object(commercial, "package") as package, patch("builtins.print"):
            with patch.object(sys, "argv", base):
                commercial.main()
                package.assert_not_called()
            with patch.object(sys, "argv", base + ["--dry-build"]):
                commercial.main()
                package.assert_called_once_with("example", b"sample", None)
            with patch.object(sys, "argv", base + ["--submit-to-apple", "profile"]):
                commercial.main()
                package.assert_called_with("example", b"sample", "profile")
