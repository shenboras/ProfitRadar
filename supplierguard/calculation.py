"""Pure Decimal calculations for cost changes and product gross margins."""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext

from supplierguard.matching import MatchedVariant

COST_UP_PCT = Decimal(5)
LOW_MARGIN_PCT = Decimal(20)

# Amounts have at most 12 digits, so 50 digits keep products exact and put quotients
# far closer to the true value than any two-decimal rounding tie can be.
_CONTEXT = Context(prec=50, rounding=ROUND_HALF_UP)
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class ReportRow:
    variant_id: str
    supplier_id: str
    supplier_sku: str
    currency: str
    effective_price: Decimal
    previous_cost: Decimal
    current_cost: Decimal
    cost_change_pct: Decimal
    margin_pct: Decimal
    status: str


def is_cost_up(previous: Decimal, current: Decimal) -> bool:
    """Compare the unrounded change with the threshold by cross multiplication."""
    with localcontext(_CONTEXT):
        return 100 * (current - previous) >= COST_UP_PCT * previous


def is_low_margin(price: Decimal, cost: Decimal) -> bool:
    """Compare the unrounded margin with the threshold by cross multiplication."""
    with localcontext(_CONTEXT):
        return 100 * (price - cost) < LOW_MARGIN_PCT * price


def cost_change_pct(previous: Decimal, current: Decimal) -> Decimal:
    return _difference_pct(current, previous, base=previous)


def margin_pct(price: Decimal, cost: Decimal) -> Decimal:
    return _difference_pct(price, cost, base=price)


def _difference_pct(minuend: Decimal, subtrahend: Decimal, base: Decimal) -> Decimal:
    with localcontext(_CONTEXT):
        rounded = (100 * (minuend - subtrahend) / base).quantize(_CENT)
    return rounded.copy_abs() if rounded.is_zero() else rounded  # never "-0.00"


def calculate_row(variant: MatchedVariant) -> ReportRow:
    price = variant.regular_price if variant.sale_price is None else variant.sale_price
    warnings = []
    if is_cost_up(variant.previous_cost, variant.current_cost):
        warnings.append("COST_UP")
    if is_low_margin(price, variant.current_cost):
        warnings.append("LOW_MARGIN")
    return ReportRow(
        variant_id=variant.variant_id,
        supplier_id=variant.supplier_id,
        supplier_sku=variant.supplier_sku,
        currency=variant.currency,
        effective_price=price,
        previous_cost=variant.previous_cost,
        current_cost=variant.current_cost,
        cost_change_pct=cost_change_pct(variant.previous_cost, variant.current_cost),
        margin_pct=margin_pct(price, variant.current_cost),
        status="|".join(warnings) or "OK",
    )
