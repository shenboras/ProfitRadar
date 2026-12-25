import unittest
from .paid import active_license
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.i18n import InputError
from profitradar.reconcile import compare, load_controls, reconcile
from profitradar.reports import EXAMPLES, FIELDS, calculate, examples


class ReconciliationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_examples(self) -> None:
        for mode in FIELDS:
            name = "standard" if mode in ("standard", "ads") else "shopify"
            expected = load_controls(EXAMPLES / f"control_{name}.csv")
            self.assertEqual(reconcile(calculate(mode, examples(mode)), mode, expected), [], mode)

    def test_invalid_controls(self) -> None:
        data = (EXAMPLES / "control_standard.csv").read_text()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "controls.csv"
            for invalid in [data.replace(",6,", ",0,"), data.replace(",67,", ",68,"),
                            data + data.splitlines()[1], data.replace("425", "425.001")]:
                path.write_text(invalid)
                with self.assertRaises(InputError):
                    load_controls(path)
            path.write_text(data.replace("358,67", "428,-3"))
            self.assertEqual(load_controls(path)["EUR"]["contribution"], -300)

    def test_currency_set(self) -> None:
        self.assertEqual([d.field for d in compare({"EUR": {}}, {"USD": {}})],
                         ["missing_result", "missing_control"])

    def test_internal_discrepancies(self) -> None:
        result = calculate("products", examples("products"))
        result.products["EUR"][0].expenses += 1
        control = load_controls(EXAMPLES / "control_shopify.csv")
        self.assertEqual(len(reconcile(result, "products", control)), 2)
        result = calculate("shopify_ads", examples("shopify_ads"))
        result.advertising["EUR"].groups[0].spend += 1
        self.assertEqual(reconcile(result, "shopify_ads", control)[0].field, "ads")
