"""v0.2 options: effective dates and configurable thresholds."""
import contextlib
import io
import random
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from supplierguard.calculation import Thresholds, calculate_row, is_cost_up, is_low_margin
from supplierguard.cli import main
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.matching import MatchedVariant
from supplierguard.options import parse_period, parse_thresholds

COMMON = "store_id,supplier_id,supplier_sku,unit,pack_size,currency"


class ErrorCase(unittest.TestCase):
    def assert_error(self, code: ErrorCode, field: str, action, *args) -> None:
        with self.assertRaises(SupplierGuardError) as caught:
            action(*args)
        self.assertEqual((caught.exception.code, caught.exception.field), (code, field))


class Period(ErrorCase):
    def test_absent_and_valid(self) -> None:
        self.assertIsNone(parse_period(None, None))
        self.assertEqual(parse_period("2024-02-29", "2024-03-01"),
                         (date(2024, 2, 29), date(2024, 3, 1)))

    def test_both_dates_are_needed(self) -> None:
        self.assert_error(ErrorCode.INCOMPLETE_DATES, "--current-date",
                          parse_period, "2026-01-01", None)
        self.assert_error(ErrorCode.INCOMPLETE_DATES, "--previous-date",
                          parse_period, None, "2026-01-01")

    def test_previous_must_be_strictly_older(self) -> None:
        for previous in ("2026-01-02", "2026-01-03", "2027-01-01"):
            with self.subTest(previous=previous):
                self.assert_error(ErrorCode.DATE_ORDER, "--previous-date",
                                  parse_period, previous, "2026-01-02")

    def test_only_real_iso_dates(self) -> None:
        for value in ("", "2026-02-29", "2026-13-01", "0000-01-01", "20260101", "2026-W01-1",
                      "01.02.2026", "2026-1-2", " 2026-01-02", "2026-01-02\n",
                      "2026-01-02T00:00", "٢٠٢٦-01-02"):
            with self.subTest(value=value):
                self.assert_error(ErrorCode.INVALID_DATE, "--previous-date",
                                  parse_period, value, "2030-01-01")
                self.assert_error(ErrorCode.INVALID_DATE, "--current-date",
                                  parse_period, "2000-01-01", value)


class ThresholdParsing(ErrorCase):
    def test_defaults_and_valid_limits(self) -> None:
        self.assertEqual(parse_thresholds(None, None), Thresholds(Decimal(5), Decimal(20)))
        self.assertEqual(parse_thresholds("0.01", "0"), Thresholds(Decimal("0.01"), Decimal(0)))
        self.assertEqual(parse_thresholds("999.99", "99.99"),
                         Thresholds(Decimal("999.99"), Decimal("99.99")))
        self.assertEqual(parse_thresholds(None, "30").cost_up_pct, Decimal(5))

    def test_invalid_values(self) -> None:
        malformed = ("", "-1", "+1", "5%", "%5", "5,5", "5.", ".5", "1.234", "1e1", "NaN",
                     "1000", " 5", "5\n", "٣")
        for value in (*malformed, "0", "0.00"):
            with self.subTest(option="cost", value=value):
                self.assert_error(ErrorCode.INVALID_COST_UP_PCT, "--cost-up-pct",
                                  parse_thresholds, value, None)
        for value in (*malformed, "100", "100.00"):
            with self.subTest(option="margin", value=value):
                self.assert_error(ErrorCode.INVALID_LOW_MARGIN_PCT, "--low-margin-pct",
                                  parse_thresholds, None, value)


class ThresholdCalculation(unittest.TestCase):
    def status(self, price: str, previous: str, current: str, thresholds: Thresholds) -> str:
        variant = MatchedVariant("v", "s", "k", "EUR", Decimal(price), None,
                                 Decimal(previous), Decimal(current))
        return calculate_row(variant, thresholds).status

    def test_exact_custom_boundaries(self) -> None:
        limits = Thresholds(Decimal("7.25"), Decimal("33.33"))
        self.assertEqual(self.status("9999", "400", "429", limits), "COST_UP")
        self.assertEqual(self.status("9999", "400", "428.99", limits), "OK")
        self.assertEqual(self.status("100", "66.67", "66.67", limits), "OK")
        self.assertEqual(self.status("100", "66.68", "66.68", limits), "LOW_MARGIN")

    def test_rounded_values_do_not_reach_threshold(self) -> None:
        limits = Thresholds(Decimal("7.25"), Decimal(30))
        self.assertEqual(self.status("99999", "10000", "10724.99", limits), "OK")
        self.assertEqual(self.status("1000", "700.01", "700.01", limits), "LOW_MARGIN")

    def test_zero_margin_threshold_flags_only_losses(self) -> None:
        limits = Thresholds(Decimal(5), Decimal(0))
        self.assertEqual(self.status("10", "10", "10", limits), "OK")
        self.assertEqual(self.status("10", "10.01", "10.01", limits), "LOW_MARGIN")

    def test_matches_exact_fractions(self) -> None:
        rng = random.Random(2)
        for _ in range(2000):
            old, new, price = (Decimal(rng.randint(1, 5000)) / 100 for _ in range(3))
            up, low = Decimal(rng.randint(1, 9999)) / 100, Decimal(rng.randint(0, 9999)) / 100
            o, n, p = Fraction(old), Fraction(new), Fraction(price)
            self.assertEqual(is_cost_up(old, new, up), 100 * (n - o) / o >= Fraction(up))
            self.assertEqual(is_low_margin(price, new, low), 100 * (p - n) / p < Fraction(low))


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.output = self.folder / "report.csv"
        self.arguments = ["--output", str(self.output)]
        for name, content in (
                ("store", f"{COMMON},variant_id,regular_price,sale_price\nM,S,1,EA,1,TRY,V,50,\n"),
                ("previous", f"{COMMON},cost\nM,S,1,EA,1,TRY,30\n"),
                ("current", f"{COMMON},cost\nM,S,1,EA,1,TRY,32.4\n")):
            path = self.folder / f"{name}.csv"
            path.write_bytes(content.encode())
            self.arguments += [f"--{name}", str(path)]

    def run_main(self, *extra: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*self.arguments, *extra])
        return code, out.getvalue(), err.getvalue()

    def status(self) -> str:
        return self.output.read_text(encoding="utf-8").strip().rsplit(",", 1)[1]

    def test_defaults_warn_that_order_is_unverified(self) -> None:
        code, out, err = self.run_main()
        self.assertEqual((code, err, self.status()), (0, "", "COST_UP"))
        self.assertIn("doğrulanmadı", out)
        self.assertIn("en az %5", out)
        self.assertIn("%20 altında", out)

    def test_custom_values_are_used_and_shown(self) -> None:
        code, out, _ = self.run_main("--cost-up-pct", "8.01", "--low-margin-pct", "35.21",
                                     "--previous-date", "2026-01-31", "--current-date", "2026-02-01")
        self.assertEqual((code, self.status()), (0, "LOW_MARGIN"))
        for part in ("en az %8.01", "%35.21 altında", "2026-01-31", "2026-02-01"):
            self.assertIn(part, out)
        self.assertNotIn("doğrulanmadı", out)

    def test_invalid_options_keep_report_and_do_not_echo_values(self) -> None:
        self.output.write_bytes(b"keep")
        for extra, code_text, option in (
                (("--cost-up-pct", "SECRET"), "INVALID_COST_UP_PCT", "--cost-up-pct"),
                (("--low-margin-pct", "-5"), "INVALID_LOW_MARGIN_PCT", "--low-margin-pct"),
                (("--previous-date", "2026-01-01"), "INCOMPLETE_DATES", "--current-date"),
                (("--previous-date", "2026-02-01", "--current-date", "2026-01-01"),
                 "DATE_ORDER", "--previous-date"),
                (("--previous-date", "SECRET", "--current-date", "2026-01-01"),
                 "INVALID_DATE", "--previous-date")):
            with self.subTest(extra=extra):
                code, out, err = self.run_main(*extra)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(code_text, err)
                self.assertIn(f"argüman {option}", err)
                self.assertNotIn("SECRET", err)
                self.assertEqual(self.output.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
