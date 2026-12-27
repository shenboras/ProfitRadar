"""Campaign attribution for a stored finance revision."""
from dataclasses import asdict
from pathlib import Path

from .ads import analyze
from .campaigns import load_campaigns
from .contracts import ContractError, batch_orders, identifier, required


def with_campaign_csv(batch: dict, path: Path) -> dict:
    """Attach the existing order/channel/campaign CSV format to a new series."""
    known = {row["external_id"] for row in batch["orders"]}
    assignments = load_campaigns(path, known)
    return {**batch, "campaign_assignments": [
        dict(order_id=key, channel=channel, campaign=campaign)
        for key, (channel, campaign) in assignments.items()
    ]}


def campaign_snapshot(batch: dict) -> dict:
    orders = batch_orders(batch)
    known = {order.order_id for order in orders}
    rows = batch["campaign_assignments"]
    if not isinstance(rows, list):
        raise ContractError("campaign_assignments: expected array")
    assignments = {}
    for index, row in enumerate(rows):
        path = f"campaign_assignments[{index}]"
        record = required(row, "order_id channel campaign", path)
        key = identifier(record["order_id"], f"{path}.order_id")
        if key not in known or key in assignments:
            raise ContractError(f"{path}.order_id: unknown or duplicate order")
        assignments[key] = (identifier(record["channel"], f"{path}.channel"),
                            identifier(record["campaign"], f"{path}.campaign"))
    return {code: [asdict(group) for group in report.groups]
            for code, report in analyze(orders, assignments).items()}


def browser_campaigns(snapshot: dict) -> list[dict]:
    groups = snapshot.get("campaigns")
    if groups is None:
        # Legacy revisions carry only store totals. No campaign is inferred.
        return [dict(currency=row["currency"], campaign=None,
                     contribution=str(row["net_sales"] - row["expenses"]))
                for row in snapshot["reports"]]
    return [dict(currency=currency, campaign=row["campaign"], contribution=str(row["contribution"]))
            for currency, rows in groups.items() for row in rows]
