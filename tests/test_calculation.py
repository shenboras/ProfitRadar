"""Pure Decimal calculations: thresholds, rounding, negative margins."""
import decimal
import random
import unittest
from decimal import Decimal
from fractions import Fraction

from supplierguard.calculation import (
    calculate_row, cost_change_pct, is_cost_up, is_low_margin, margin_pct)
from supplierguard.matching import MatchedVariant


def variant(regular: str, sale: str | None, previous: str, current: str) -> MatchedVariant:
    return MatchedVariant(
        variant_id="A-9", supplier_id="007", supplier_sku="x.1", currency="TRY",
        regular_price=Decimal(regular), sale_price=None if sale is None else Decimal(sale),
        previous_cost=Decimal(previous), current_cost=Decimal(current))


def half_up(value: Fraction) -> Decimal:
    """Independent integer implementation of ROUND_HALF_UP with two decimals."""
    cents = (abs(value) * 200 + 1) // 2
    return Decimal(int(cents if value >= 0 else -cents)).scaleb(-2)


class Thresholds(unittest.TestCase):
    def test_cost_up_is_inclusive_at_five_percent(self) -> None:
        self.assertTrue(is_cost_up(Decimal("37.40"), Decimal("39.27")))
        self.assertFalse(is_cost_up(Decimal("37.40"), Decimal("39.26")))

    def test_low_margin_is_exclusive_at_twenty_percent(self) -> None:
        self.assertFalse(is_low_margin(Decimal("12.35"), Decimal("9.88")))
        self.assertTrue(is_low_margin(Decimal("12.35"), Decimal("9.89")))

    def test_cost_change_that_only_rounds_to_five_is_ok(self) -> None:
        row = calculate_row(variant("9999.99", None, "1000.00", "1049.99"))
        self.assertEqual((str(row.cost_change_pct), row.status), ("5.00", "OK"))

    def test_margin_that_only_rounds_to_twenty_is_low(self) -> None:
        row = calculate_row(variant("1000.00", None, "800.01", "800.01"))
        self.assertEqual((str(row.margin_pct), row.status), ("20.00", "LOW_MARGIN"))


class Calculation(unittest.TestCase):
    def test_sale_price_is_effective_price(self) -> None:
        row = calculate_row(variant("200.00", "80.00", "60.00", "66.00"))
        self.assertEqual(row.effective_price, Decimal("80.00"))
        self.assertEqual(row.margin_pct, Decimal("17.50"))
        self.assertEqual(row.status, "COST_UP|LOW_MARGIN")

    def test_regular_price_without_sale(self) -> None:
        row = calculate_row(variant("200.00", None, "60.00", "66.00"))
        self.assertEqual((row.effective_price, row.status), (Decimal("200.00"), "COST_UP"))

    def test_negative_margin(self) -> None:
        self.assertEqual(margin_pct(Decimal("40"), Decimal("50")), Decimal("-25.00"))

    def test_ties_round_away_from_zero(self) -> None:
        self.assertEqual(str(cost_change_pct(Decimal("800"), Decimal("801"))), "0.13")
        self.assertEqual(str(cost_change_pct(Decimal("800"), Decimal("799"))), "-0.13")

    def test_no_negative_zero(self) -> None:
        self.assertEqual(str(cost_change_pct(Decimal("99999"), Decimal("99998.99"))), "0.00")

    def test_extreme_amounts(self) -> None:
        self.assertEqual(str(cost_change_pct(Decimal("0.01"), Decimal("9999999999.99"))),
                         "99999999999800.00")

    def test_matches_exact_fractions_and_ignores_global_context(self) -> None:
        rng = random.Random(20)
        with decimal.localcontext() as context:
            context.prec = 3
            for _ in range(3000):
                top = 10 ** rng.randint(1, 12)
                price, old, new = (Decimal(rng.randint(1, top)).scaleb(-2, decimal.Context(prec=20))
                                   for _ in range(3))
                p, o, n = Fraction(price), Fraction(old), Fraction(new)
                change, margin = 100 * (n - o) / o, 100 * (p - n) / p
                self.assertEqual(cost_change_pct(old, new), half_up_exact(change))
                self.assertEqual(margin_pct(price, new), half_up_exact(margin))
                self.assertEqual(is_cost_up(old, new), change >= 5)
                self.assertEqual(is_low_margin(price, new), margin < 20)


def half_up_exact(value: Fraction) -> Decimal:
    with decimal.localcontext(decimal.Context(prec=60)):
        return half_up(value)


if __name__ == "__main__":
    unittest.main()
