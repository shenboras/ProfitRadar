"""Validated input records shared by the parsing and matching layers."""
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Generic, NamedTuple, TypeVar


class Key(NamedTuple):
    store_id: str
    supplier_id: str
    supplier_sku: str


@dataclass(frozen=True)
class SupplierRow:
    key: Key
    unit: str
    pack_size: int
    currency: str
    line: int


@dataclass(frozen=True)
class StoreRow(SupplierRow):
    variant_id: str
    regular_price: Decimal
    sale_price: Decimal | None


@dataclass(frozen=True)
class CostRow(SupplierRow):
    cost: Decimal


Row = TypeVar("Row", bound=SupplierRow, covariant=True)


@dataclass(frozen=True)
class Table(Generic[Row]):
    path: Path
    rows: tuple[Row, ...]
