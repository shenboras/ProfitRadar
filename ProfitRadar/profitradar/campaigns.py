"""Optional one-to-one assignment of orders to advertising campaigns."""

from pathlib import Path

from .ads import Campaign
from .i18n import InputError
from .tables import identifier, read_table


def load_campaigns(path: Path, valid_orders: set[str]) -> dict[str, Campaign]:
    assignments: dict[str, Campaign] = {}

    def add(row: dict[str, str]) -> None:
        name = identifier(row["order_id"], "order_id")
        if name not in valid_orders:
            raise InputError("unknown_order", name)
        if name in assignments:
            raise InputError("duplicate", name)
        assignments[name] = (identifier(row["channel"], "channel"),
                             identifier(row["campaign"], "campaign"))

    read_table(path, {"order_id", "channel", "campaign"}, add)
    return assignments
