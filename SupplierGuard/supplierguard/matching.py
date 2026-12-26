"""Exact matching of store variants with previous and current supplier costs."""
from dataclasses import dataclass, replace
from decimal import Decimal

from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.models import CostRow, Key, StoreRow, Table


@dataclass(frozen=True)
class MatchedVariant:
    variant_id: str
    supplier_id: str
    supplier_sku: str
    currency: str
    regular_price: Decimal
    sale_price: Decimal | None
    previous_cost: Decimal
    current_cost: Decimal


def match_tables(store: Table[StoreRow], previous: Table[CostRow],
                 current: Table[CostRow]) -> list[MatchedVariant]:
    """Match validated tables or raise; no row is ever guessed or dropped."""
    previous_by_key = _index_costs(store, previous)
    current_by_key = _index_costs(store, current)
    for table, costs in ((previous, previous_by_key), (current, current_by_key)):
        _check_attributes(store, table, costs)
    _check_single_currency(store)
    return [
        MatchedVariant(row.variant_id, row.key.supplier_id, row.key.supplier_sku, row.currency,
                       row.regular_price, row.sale_price,
                       previous_by_key[row.key].cost, current_by_key[row.key].cost)
        for row in store.rows
    ]


def split_unlisted(store: Table[StoreRow], previous: Table[CostRow],
                   current: Table[CostRow]) -> tuple[Table[StoreRow], tuple[StoreRow, ...]]:
    """Separate store rows that neither supplier file mentions.

    A key found in only one supplier file stays in the table, so match_tables still
    reports its missing cost.
    """
    known = {row.key for table in (previous, current) for row in table.rows}
    listed = tuple(row for row in store.rows if row.key in known)
    unlisted = tuple(row for row in store.rows if row.key not in known)
    return replace(store, rows=listed), unlisted


def _index_costs(store: Table[StoreRow], costs: Table[CostRow]) -> dict[Key, CostRow]:
    """Index costs after checking that both key sets are identical."""
    store_keys = {row.key for row in store.rows}
    for row in costs.rows:
        if row.key not in store_keys:
            raise SupplierGuardError(ErrorCode.UNKNOWN_KEY, costs.path, row.line, "supplier_sku")
    by_key = {row.key: row for row in costs.rows}
    for store_row in store.rows:
        if store_row.key not in by_key:
            raise SupplierGuardError(ErrorCode.MISSING_KEY, costs.path, field="supplier_sku",
                                     other_path=store.path, other_line=store_row.line)
    return by_key


def _check_attributes(store: Table[StoreRow], table: Table[CostRow],
                      costs: dict[Key, CostRow]) -> None:
    for expected in store.rows:
        actual = costs[expected.key]
        for field, code, matches in (
            ("unit", ErrorCode.UNIT_MISMATCH, actual.unit == expected.unit),
            ("pack_size", ErrorCode.PACK_MISMATCH, actual.pack_size == expected.pack_size),
            ("currency", ErrorCode.CURRENCY_MISMATCH, actual.currency == expected.currency),
        ):
            if not matches:
                raise SupplierGuardError(code, table.path, actual.line, field,
                                         other_path=store.path, other_line=expected.line)


def _check_single_currency(store: Table[StoreRow]) -> None:
    first = store.rows[0]
    for row in store.rows:
        if row.currency != first.currency:
            raise SupplierGuardError(ErrorCode.MIXED_CURRENCIES, store.path, row.line, "currency",
                                     other_line=first.line)
