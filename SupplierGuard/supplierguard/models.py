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
    skipped_rows: int = 0


@dataclass(frozen=True)
class FileMapping:
    """Where each field of one input file comes from."""
    columns: dict[str, str]  # field -> source column name
    constants: dict[str, str]  # field -> validated text used for every row
    skip_empty_rows: bool = False
    delimiter: str = ","
    decimal_separator: str = "."


@dataclass(frozen=True)
class ColumnMapping:
    store: FileMapping
    supplier: FileMapping
