"""Derive a finance batch revision from a scoped SupplierGuard approval."""
from copy import deepcopy

from .contracts import ContractError, calculate_batch, cost_index, day, identifier, required
from .supplier_signals import SupplierSignals


def recalculate_with_approval(
    service: SupplierSignals, actor: str, tenant: str, store: str,
    event_id: str, batch: dict, *, revision_id: str,
) -> tuple[dict, list]:
    """Return the revised batch and reports. Leave the input snapshot intact."""
    required(batch, "tenant_id store_id batch_id cost_versions", "batch")
    if (batch["tenant_id"], batch["store_id"]) != (tenant, store):
        raise PermissionError("batch_scope_mismatch")
    identifier(revision_id, "revision_id")
    approval = service.approved_cost(actor, tenant, store, event_id)
    return _recalculate(batch, event_id, approval, revision_id)


def _recalculate(batch, event_id, approval, revision_id):
    versions = batch["cost_versions"]
    cost_index(versions)

    for version in versions:
        if version.get("approval_ref") != event_id:
            continue
        if any(version.get(key) != approval[key] for key in
               ("variant_id", "currency", "unit_cost", "valid_from", "source_ref")):
            raise ContractError("approval_revision_conflict")
        revision = deepcopy(batch)
        return revision, calculate_batch(revision)

    if revision_id == batch["batch_id"]:
        raise ContractError("revision_id_reused")
    start = day(approval["valid_from"], "approval.valid_from")
    revision = deepcopy(batch)
    for version in revision["cost_versions"]:
        if (version["variant_id"], version["currency"]) != (approval["variant_id"], approval["currency"]):
            continue
        lower = day(version["valid_from"], "cost.valid_from")
        upper = day(version["valid_to"], "cost.valid_to") if version["valid_to"] is not None else None
        if start == lower:
            raise ContractError("cost_start_conflict")
        if lower < start and (upper is None or start < upper):
            approval["valid_to"] = version["valid_to"]
            version["valid_to"] = approval["valid_from"]
            break
    else:
        raise ContractError("no_cost_interval_to_replace")

    revision["cost_versions"].append(approval)
    revision["supersedes"] = batch["batch_id"]
    revision["batch_id"] = revision_id
    return revision, calculate_batch(revision)
