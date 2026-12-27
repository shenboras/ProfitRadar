"""Adapt exported SupplierGuard cost report rows to scoped cost proposals."""
import csv
import hashlib
import io
import json

from .contracts import ContractError, currency_of, day, identifier
from .reader import PRECISION, parse_amount

MAX_UPLOAD = 2 * 1024 * 1024
HEADER = ("variant_id", "supplier_id", "supplier_sku", "currency", "effective_price",
          "previous_cost", "current_cost", "cost_change_pct", "margin_pct", "status")


class MappingIssues(ContractError):
    def __init__(self, issues):
        self.issues = issues
        super().__init__(", ".join(sorted({item["reason"] for item in issues})))


def import_report(service, actor, tenant, store, content: bytes, observed_on: str) -> dict:
    day(observed_on, "observed_on")
    if not isinstance(content, bytes) or not 0 < len(content) <= MAX_UPLOAD:
        raise ContractError("supplier_report_size")
    try:
        text = content.decode("utf-8-sig")
        delimiter = ";" if text.startswith("variant_id;") else ","
        rows = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
        if tuple(next(rows, ())) != HEADER:
            raise ContractError("supplier_report_header")

        parsed = []
        for row in rows:
            if len(row) != len(HEADER):
                raise ContractError(f"supplier_report_width:{rows.line_num}")
            parsed.append((rows.line_num, *_signal(dict(zip(HEADER, row, strict=True)), observed_on, delimiter)))
    except (UnicodeDecodeError, csv.Error) as error:
        raise ContractError("supplier_report_csv") from error

    with service._connect() as db:
        db.execute("BEGIN IMMEDIATE")
        service._authorize(db, actor, tenant, store)
        issues = []
        candidates_by_sku = {}
        changed = {}
        unchanged = 0
        repeats = 0
        for line, variant, signal in parsed:
            if signal is None:
                unchanged += 1
                continue
            event = signal["event_id"]
            if event in changed:
                repeats += 1
                continue
            changed[event] = (variant, signal)
            key = signal["supplier_id"], signal["supplier_sku"]
            if key not in candidates_by_sku:
                candidates_by_sku[key] = service._candidates(db, tenant, store, *key)
            candidates = candidates_by_sku[key]
            if candidates != [variant]:
                reason = ("missing_mapping" if not candidates else
                          "ambiguous_mapping" if len(candidates) > 1 else "variant_mapping_mismatch")
                issues.append(dict(line=line, supplier_id=key[0], supplier_sku=key[1],
                                   reported_variant=variant, candidates=candidates, reason=reason))
        if issues:
            raise MappingIssues(issues)

        created = 0
        for variant, signal in changed.values():
            _, inserted = service._receive(db, tenant, store, signal, expected_variant=variant)
            created += inserted
    return dict(created=created, repeated=len(changed) + repeats - created, unchanged=unchanged)


def _signal(row, observed_on, delimiter):
    variant, supplier, sku = (identifier(row[key], key) for key in HEADER[:3])
    currency = currency_of(row, "supplier_report")

    def cost(field):
        value = row[field]
        if delimiter == ";":
            if "." in value:
                raise ContractError(f"supplier_report_decimal:{field}")
            value = value.replace(",", ".")
        return str(parse_amount(value, PRECISION[currency], field))

    previous, current = cost("previous_cost"), cost("current_cost")
    if previous == current:
        return variant, None
    identity = [observed_on, variant, supplier, sku, currency, previous, current]
    digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode("utf-8")).hexdigest()
    reference = "supplierguard:report:v1:" + digest
    return variant, dict(
        schema_version=1, event_id=reference, source_ref=reference,
        supplier_id=supplier, supplier_sku=sku, observed_on=observed_on, currency=currency,
        previous_cost=dict(currency=currency, minor_units=previous),
        new_cost=dict(currency=currency, minor_units=current),
    )
