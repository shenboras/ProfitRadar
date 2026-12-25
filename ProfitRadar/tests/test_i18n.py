import unittest
from io import StringIO

from profitradar.i18n import LANGUAGES, MESSAGES, InputError
from profitradar.reader import read_orders
from .test_reader import HEADER, ROW


class LanguageTests(unittest.TestCase):
    def test_catalog(self) -> None:
        for key, messages in MESSAGES.items():
            self.assertEqual(len(messages), len(LANGUAGES), key)
            self.assertTrue(all(messages), key)
            self.assertEqual(len({text.count("{}") for text in messages}), 1, key)

    def test_nested_error(self) -> None:
        with self.assertRaises(InputError) as failure:
            read_orders(StringIO(HEADER + "\n" + ROW.replace(",45,", ",-1,")))
        for lang, prefix in zip(LANGUAGES, ["Satır", "Line", "Ред"]):
            self.assertIn(prefix + " 2 — product_cost", failure.exception.localized(lang))
