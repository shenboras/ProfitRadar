import unittest
from .paid import active_license
from decimal import Decimal

from profitradar.document import sections
from profitradar.i18n import LANGUAGES
from profitradar.reports import FIELDS, calculate, examples


class DocumentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_all_modes(self) -> None:
        for mode in FIELDS:
            result = calculate(mode, examples(mode))
            for lang in LANGUAGES:
                for section in sections(result, mode, lang):
                    self.assertTrue(section.rows)
                    for row in section.rows:
                        self.assertEqual(len(section.headers), len(row))

    def test_values(self) -> None:
        report, = sections(calculate("standard", examples("standard")), "standard", "tr")
        self.assertEqual(report.summary[3][1].value, Decimal("67"))
        self.assertEqual(report.summary[4][1].text, "%15,76")
        self.assertEqual(report.rows[3][-1].text, "-17,00")
