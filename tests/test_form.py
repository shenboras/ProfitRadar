"""Form rules of the window, checked without opening one."""
import unittest
from dataclasses import replace
from pathlib import Path

from supplierguard import messages
from supplierguard.form import FormError, FormValues, build_request, unlisted_path_for

FILLED = FormValues(store="s.csv", previous="p.csv", current="c.csv", mapping="m.csv",
                    previous_date="01.11.2026", current_date="1.12.2026", cost_up="5",
                    low_margin="20", excel=True, other_suppliers=False)
OUTPUT = Path("out") / "rapor.csv"


class Form(unittest.TestCase):
    def assert_message(self, expected: str, **changes) -> None:
        with self.assertRaises(FormError) as caught:
            build_request(replace(FILLED, **changes), OUTPUT)
        self.assertIn(expected, str(caught.exception))

    def test_complete_form(self) -> None:
        request = build_request(replace(FILLED, cost_up="7,5", low_margin=" 25 "), OUTPUT)
        self.assertEqual((request.store, request.previous, request.current, request.mapping),
                         (Path("s.csv"), Path("p.csv"), Path("c.csv"), Path("m.csv")))
        self.assertEqual((request.previous_date, request.current_date),
                         ("2026-11-01", "2026-12-01"))
        self.assertEqual((request.cost_up_pct, request.low_margin_pct), ("7.5", "25"))
        self.assertEqual((request.output, request.unlisted_output, request.output_format),
                         (OUTPUT, None, "excel-tr"))

    def test_standard_format_without_mapping_or_dates(self) -> None:
        request = build_request(replace(FILLED, mapping="", previous_date="", current_date="",
                                        excel=False), OUTPUT)
        self.assertEqual((request.mapping, request.previous_date, request.current_date,
                          request.output_format), (None, None, None, "standard"))

    def test_missing_files_are_named_together(self) -> None:
        self.assert_message(messages.FORM_LABELS["store"], store="", current=" ")
        self.assert_message(messages.FORM_LABELS["current"], store="", current=" ")

    def test_dates(self) -> None:
        for value in ("2026-11-01", "31.02.2026", "01/11/2026", "1.11.26", "bugün", "٠١.11.2026"):
            with self.subTest(value=value):
                self.assert_message("GG.AA.YYYY", previous_date=value)
        self.assert_message(messages.FORM_LABELS["current_date"], current_date="")
        self.assert_message(messages.FORM_LABELS["previous_date"], mapping="", previous_date="")
        self.assert_message("eski olmalı", previous_date="01.12.2026")
        self.assert_message("eski olmalı", previous_date="02.12.2026")

    def test_thresholds(self) -> None:
        for value in ("", "0", "%5", "5,5,5", "1.000", "x"):
            with self.subTest(value=value):
                self.assert_message(messages.FORM_LABELS["cost_up"], cost_up=value)
        self.assert_message(messages.FORM_LABELS["low_margin"], low_margin="100")

    def test_other_suppliers(self) -> None:
        self.assert_message(messages.FORM_LABELS["mapping"], mapping="", other_suppliers=True)
        request = build_request(replace(FILLED, other_suppliers=True), OUTPUT)
        self.assertEqual(request.unlisted_output, unlisted_path_for(OUTPUT))
        self.assertEqual(unlisted_path_for(OUTPUT), Path("out") / "rapor-disarida-kalanlar.csv")

    def test_messages_do_not_mention_command_line_options(self) -> None:
        for changes in ({"cost_up": "x"}, {"low_margin": "x"}, {"previous_date": "x"},
                        {"current_date": ""}, {"previous_date": "03.12.2026"}, {"store": ""},
                        {"mapping": "", "other_suppliers": True}):
            with self.subTest(changes=changes), self.assertRaises(FormError) as caught:
                build_request(replace(FILLED, **changes), OUTPUT)
            self.assertNotIn("--", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
