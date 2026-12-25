import unittest
from datetime import date
from importlib.util import find_spec

from profitradar.licensing import License, verify


@unittest.skipUnless(find_spec("cryptography"), "cryptography")
class LicenseTests(unittest.TestCase):
    def setUp(self) -> None:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key().public_bytes_raw()
        self.payload = License("Örnek", date(2026, 1, 2), date(2026, 1, 3)).payload()
        self.data = self.key.sign(self.payload) + self.payload

    def test_inclusive_dates(self) -> None:
        for day, state in enumerate(["future", "active", "active", "expired"], 1):
            self.assertEqual(verify(self.data, self.public, date(2026, 1, day)).key, "license_" + state)

    def test_reject_modified_or_wrong_key(self) -> None:
        for data in [b"", self.data[:-1], self.data + b"x", bytes(4097)]:
            self.assertEqual(verify(data, self.public).key, "license_invalid")
        self.assertEqual(verify(self.data, bytes(32)).key, "license_invalid")

    def test_signed_wrong_product_or_plan(self) -> None:
        for payload in [self.payload.replace(b"profitradar", b"other"),
                        self.payload.replace(b'"pro"', b'"other"'), b"{}"]:
            self.assertEqual(verify(self.key.sign(payload) + payload, self.public).key, "license_invalid")

    def test_owner_validation(self) -> None:
        for owner in ["", "   ", "a\nb", "a" * 49]:
            with self.assertRaises(ValueError):
                License(owner, date.today(), date.today())
