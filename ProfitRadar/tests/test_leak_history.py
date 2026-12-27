import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.leak_history import track
from .test_leaks import order


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.previous = [order("old", 1, 1200), order("fixed", 3, 1200), order("ok", 5, 500)]
        self.use("save", self.previous)

    def use(self, operation, rows, store="store"):
        return track(self.root, store, "full", 7, rows, "2026-01-01", "2026-01-07", operation)

    def test_repeat(self):
        rows = [order("fixed", 3, 1000), order("ok", 5, 1100), order("added", 7, 1100)]
        result = self.use("compare", rows)
        self.assertEqual(result["states"], {"fixed":"resolved", "ok":"new", "added":"unseen"})
        self.assertEqual(result["missing"], 1)
        self.assertEqual(result, self.use("compare", rows))
        self.assertNotIn("fixed", next(self.root.glob("*.json")).read_text())

    def test_isolation(self):
        with self.assertRaises(ValueError):
            self.use("compare", self.previous, "other")
        self.assertEqual(self.use("compare", [order("old", 2, 0)])["missing"], 2)
        self.use("forget", self.previous)
        self.assertFalse(list(self.root.iterdir()))
