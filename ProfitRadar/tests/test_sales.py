import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from profitradar.licensing import verify
from tools.sales import generate


class SalesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.key = Ed25519PrivateKey.generate()
        self.ledger = Path(self.enterContext(TemporaryDirectory())) / "sales.sqlite3"
        self.start = date(2027, 1, 1)

    def sell(self, customer: str, ref: str, price: int, plan: str = "pro") -> tuple[str, bytes]:
        return generate(self.key, self.ledger, customer, ref, "Shop", plan, self.start, price)

    def test_first_fifty(self) -> None:
        self.sell("0", "preview", 0, "trial")
        self.sell("0", "pilot", 0, "pilot")
        for i in range(50):
            self.assertEqual(self.sell(str(i), str(i), 49)[0], "launch")
        with self.assertRaises(ValueError):
            self.sell("51", "51", 49)
        self.assertEqual(self.sell("51", "51", 79)[0], "annual")

    def test_renewal(self) -> None:
        self.sell("1", "initial", 49)
        with self.assertRaises(ValueError):
            self.sell("1", "early", 49)
        offer, data = self.sell("1", "early", 79)
        self.assertEqual(offer, "renewal")
        status = verify(data, self.key.public_key().public_bytes_raw(), self.start)
        self.assertEqual(status.license.end, date(2028, 12, 31))

    def test_retry(self) -> None:
        first = self.sell("1", "trial", 0, "trial")
        self.assertEqual(self.sell("1", "trial", 0, "trial"), first)
        with self.assertRaises(ValueError):
            self.sell("2", "trial", 0, "trial")
        with self.assertRaises(ValueError):
            self.sell("1", "another", 0, "trial")
        self.assertEqual(self.ledger.stat().st_mode & 0o777, 0o600)
