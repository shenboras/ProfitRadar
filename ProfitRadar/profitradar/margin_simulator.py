"""Read-only single-unit price scenarios using ProfitRadar contribution."""
from fractions import Fraction

from .contracts import ContractError, currency_of, day, identifier, money, required
from .engine import Order
from .i18n import InputError
from .reader import PRECISION, parse_amount

BASIS = 10_000


def _ceil(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def _smallest_price(order_at_price, fixed: int, fee_rate: int, target: int) -> Order:
    headroom = BASIS - fee_rate - target
    if headroom <= 0:
        raise ContractError("Komisyon oranı ve hedef katkı oranı toplamı %100'ün altında olmalı.")
    # Unrounded fees give a lower bound. Rounding adds less than one minor unit.
    lower = max(1, _ceil(fixed * BASIS, headroom))
    upper = max(lower, _ceil((fixed + 1) * BASIS, headroom))
    for price in range(lower, upper + 1):
        order = order_at_price(price)
        if order.contribution * BASIS >= order.net_sales * target:
            return order
    raise AssertionError("price bound violated")


def simulate(snapshot: dict, payload: object) -> dict:
    fields = "variant_id currency effective_on shipping_cost ads other_cost fixed_fee fee_pct target_pct"
    data = required(payload, fields, "scenario")
    variant = identifier(data["variant_id"], "variant_id")
    currency = currency_of(data, "scenario")
    effective = day(data["effective_on"], "effective_on")
    effective_text = effective.isoformat()
    versions = [
        row for row in snapshot["batch"]["cost_versions"]
        if row["variant_id"] == variant and row["currency"] == currency
        and row["valid_from"] <= effective_text
        and (row["valid_to"] is None or effective_text < row["valid_to"])
    ]
    if len(versions) != 1 or not versions[0].get("approval_ref"):
        raise ContractError("Seçilen tarih ve para birimi için onaylı SKU maliyeti yok.")
    version = versions[0]
    cost = money(version["unit_cost"], currency, "unit_cost")

    def decimal(field: str, precision: int) -> int:
        value = data[field]
        if not isinstance(value, str):
            raise ContractError(f"{field}: ondalık metin gerekli")
        try:
            return parse_amount(value.replace(",", "."), precision, field)
        except InputError as error:
            raise ContractError(str(error)) from error

    digits = PRECISION[currency]
    shipping, ads, other, fixed_fee = (
        decimal(field, digits) for field in ("shipping_cost", "ads", "other_cost", "fixed_fee")
    )
    fee_rate = decimal("fee_pct", 2)
    target = decimal("target_pct", 2)
    fixed = cost + shipping + ads + other + fixed_fee

    def order_at_price(price: int) -> Order:
        variable_fee = _ceil(price * fee_rate, BASIS)
        return Order("scenario", effective, currency, price, 0, 0, cost, shipping,
                     fixed_fee + variable_fee, ads, other)

    def result(order: Order) -> dict:
        rate = Fraction(order.contribution * BASIS, order.net_sales)
        return dict(price=str(order.sales), fees=str(order.fees), contribution=str(order.contribution),
                    achieved_bps=str(round(rate)))

    return dict(revision=snapshot["revision"], variant_id=variant, currency=currency,
                unit_cost=str(cost), approval_ref=version["approval_ref"],
                break_even=result(_smallest_price(order_at_price, fixed, fee_rate, 0)),
                target=result(_smallest_price(order_at_price, fixed, fee_rate, target)))
