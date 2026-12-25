import unittest
from datetime import date, timedelta
from unittest.mock import patch

from profitradar.access import require
from profitradar.i18n import InputError
from profitradar.licensing import License, Status, verify
from profitradar.plans import PRO_FEATURES, STANDARD_MODES, last_day, reminder


class PlanTests(unittest.TestCase):
    def test_calendar(self) -> None:
        start = date(2027, 1, 1)
        self.assertEqual(last_day("trial", start), date(2027, 1, 14))
        self.assertEqual(last_day("pilot", start), date(2027, 1, 30))
        self.assertEqual(last_day("annual", start), date(2027, 12, 31))
        self.assertEqual(last_day("launch", date(2028, 2, 29)), date(2029, 2, 28))

    def test_reminders(self) -> None:
        start = date(2027, 1, 1)
        for days in (30, 7, 1, 0):
            self.assertEqual(reminder(start + timedelta(days=days), start), days)
        self.assertIsNone(reminder(start + timedelta(days=8), start))

    def test_access(self) -> None:
        for state in ("free", "invalid", "future", "expired", "config", "dependency"):
            with patch("profitradar.license_store.current", return_value=Status("license_" + state)):
                for feature in STANDARD_MODES:
                    require(feature)
                for feature in PRO_FEATURES | {"bad"}:
                    with self.assertRaises(InputError):
                        require(feature)

    def test_signed_offers(self) -> None:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from tools.issuer import issue

        key = Ed25519PrivateKey.generate()
        start = date(2027, 1, 1)
        for offer in ("annual", "launch", "trial", "pilot", "renewal", "legacy"):
            end = last_day("annual" if offer == "legacy" else offer, start)
            license = License("A", start, end, offer)
            data = issue(key, license)
            status = verify(data, key.public_key().public_bytes_raw(), end)
            self.assertEqual(status.license, license)
            with patch("profitradar.license_store.current", return_value=status):
                for feature in PRO_FEATURES:
                    require(feature)
            self.assertEqual(verify(data, key.public_key().public_bytes_raw(),
                                    end + timedelta(days=1)).key, "license_expired")
