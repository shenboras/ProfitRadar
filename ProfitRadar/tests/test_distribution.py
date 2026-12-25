import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_mac


class DistributionTests(unittest.TestCase):
    def test_approved_examples(self) -> None:
        files = build_mac.assets()
        self.assertEqual(len(files), 9)
        self.assertEqual(len(set(files)), len(files))
        self.assertTrue(all(p.suffix == ".csv" for p in files))

    def test_unapproved_sample(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "examples").mkdir()
            for source in build_mac.assets():
                (root / "examples" / source.name).write_bytes(source.read_bytes())
            (root / "examples/orders.csv").write_text("changed")
            with patch.object(build_mac, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "Unapproved sample"):
                    build_mac.assets()
