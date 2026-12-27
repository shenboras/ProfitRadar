from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from profitradar.revision_view import compare, load_history, main, render
from . import test_finance_revisions


class RevisionViewTests(unittest.TestCase):
    def setUp(self):
        setup = test_finance_revisions.FinanceRevisionTests()
        self.addCleanup(setup.doCleanups)
        setup.setUp()
        self.setup = setup
        setup.approval.approve()
        setup.service.apply_approval(*setup.scope, setup.series, setup.approval.event)
        self.args = (setup.service.database, *setup.scope, setup.series)

    def test_effective_interval_and_direction(self):
        before, after = load_history(*self.args)
        effective = self.setup.approval.effective.isoformat()
        costs, totals = compare(before, after)
        self.assertEqual(costs, [("A", "EUR", effective, None, 5000, 5500, 500)])
        self.assertEqual(totals[0][-1], -500)
        self.assertEqual(totals[1][-1], 0)
        self.assertEqual(compare(after, before)[0][0][-1], -500)
        self.assertEqual(compare(after, after)[0], [])

    def test_cli_and_safe_output(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.html"
            argv = [*map(str, self.args), "1", "2", str(path)]
            self.assertEqual(main(argv), 0)
            html = path.read_text(encoding="utf-8")
            for value in ("Revizyon 1 → 2", "−5,00 EUR", "55,00 EUR", "supplier-change-1"):
                self.assertIn(value, html)
            with self.assertRaises(SystemExit):
                main(argv)
            self.assertEqual(path.read_text(encoding="utf-8"), html)

    def test_access_and_unknown_revision(self):
        db, _, tenant, store, series = self.args
        self.setup.service.grant("bob", "other", store)
        with self.assertRaises(PermissionError):
            load_history(db, "bob", tenant, store, series)
        self.assertEqual(load_history(db, "bob", "other", store, series), [])
        history = load_history(*self.args)
        with self.assertRaises(LookupError):
            render(history, 1, 99)
        history[0]["batch"]["batch_id"] = "<script>"
        self.assertIn("&lt;script&gt;", render(history, 1, 2))
