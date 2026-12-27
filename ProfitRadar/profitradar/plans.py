"""Commercial terms shared by the issuer and the offline application."""

from calendar import monthrange
from datetime import date, timedelta

ANNUAL_EUR = 79
LAUNCH_EUR = 49
LAUNCH_LIMIT = 50
FREE_DAYS = {"trial": 14, "pilot": 30}
OFFERS = {"annual": ANNUAL_EUR, "launch": LAUNCH_EUR, "renewal": ANNUAL_EUR,
          "trial": 0, "pilot": 0}
STANDARD_MODES = frozenset({"standard", "cost", "full"})
PRO_FEATURES = frozenset({"leaks", "products", "ads", "shopify_ads", "reconcile", "xlsx", "pdf", "branded"})


def last_day(offer: str, start: date) -> date:
    """Inclusive UTC dates. A leap-day purchase includes the next February 28."""
    if offer not in OFFERS:
        raise ValueError("Unknown offer")
    if offer in FREE_DAYS:
        return start + timedelta(days=FREE_DAYS[offer] - 1)
    if start.day > monthrange(start.year + 1, start.month)[1]:
        return start.replace(year=start.year + 1, day=28)
    return start.replace(year=start.year + 1) - timedelta(days=1)


def reminder(end: date, today: date) -> int | None:
    remaining = (end - today).days
    return remaining if remaining in (30, 7, 1, 0) else None
