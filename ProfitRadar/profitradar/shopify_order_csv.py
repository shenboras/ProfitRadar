"""Read anonymized Shopify order exports into the local contribution snapshot."""

import csv
import io
import re

from .contracts import ContractError
from .i18n import InputError
from .inputs import Records
from .reader import parse_amount
from .shopify import REQUIRED, start_purchase
from .shopify_order_sync import _timestamp
from .tables import identifier, precision

CSV_SCOPE = "local-pilot-operator", "nexvora-csv", "seller-pilot"
CSV_SHOP = "shopify-csv-merchant"
CSV_UPLOAD_LIMIT = 2 * 1024 * 1024
_REQUIRED = REQUIRED | {"Financial Status", "Cancelled at", "Taxes", "Total"}
_OPTIONAL = {"Lineitem id", "Lineitem price", "Discount Amount", "sales_basis"}
_LINE_COLUMNS = {"Lineitem sku", "Lineitem quantity", "Lineitem id", "Lineitem price"}
_STATUSES = {
    "paid": "PAID", "authorized": "AUTHORIZED", "partially_paid": "PARTIALLY_PAID",
    "partially_refunded": "PARTIALLY_REFUNDED", "refunded": "REFUNDED", "pending": "PENDING",
    "voided": "VOIDED", "expired": "EXPIRED",
}


def _money(units, currency):
    return dict(currency=currency, minor_units=str(units))


def _order_snapshot(row):
    purchase = start_purchase(row)
    stamp = _timestamp(row["Created at"])
    currency = purchase.currency
    return dict(
        external_id=purchase.name, created_at=stamp, updated_at=stamp, taxes_included=False,
        financial_status=_STATUSES[row["Financial Status"].lower()],
        cancelled_at=_timestamp(row["Cancelled at"]) if row["Cancelled at"] else None,
        totals=dict(
            original_subtotal=_money(purchase.subtotal, currency),
            original_shipping=_money(purchase.shipping, currency),
            current_total=_money(parse_amount(row["Total"], precision(currency), "Total"), currency),
            current_tax=_money(parse_amount(row["Taxes"], precision(currency), "Taxes"), currency),
            refunded=_money(purchase.refunded, currency),
        ),
        lines=[],
    )


class ShopifyCsvOrders:
    def __init__(self, content):
        self.content = content
        self.shop = CSV_SHOP

    def snapshots(self):
        if not isinstance(self.content, bytes) or not 0 < len(self.content) <= CSV_UPLOAD_LIMIT:
            raise ContractError("CSV dosyası boş veya 2 MiB sınırını aşıyor.")
        with io.TextIOWrapper(io.BytesIO(self.content), encoding="utf-8-sig", newline="") as stream:
            reader = Records(stream)
            try:
                header = [column.strip() for column in next(reader, ())]
            except (csv.Error, UnicodeError, InputError):
                raise ContractError("CSV başlığı UTF-8 olarak okunamadı.") from None
            if set(header) - (_REQUIRED | _OPTIONAL):
                raise ContractError("CSV yalnız izin verilen sipariş alanlarını içerebilir. Müşteri ve diğer ek sütunları kaldırın.")
            if not _REQUIRED.issubset(header) or len(header) != len(set(header)):
                raise ContractError("CSV başlığı geçersiz. Zorunlu sipariş alanları eksiksiz ve benzersiz olmalı.")

            orders = {}
            originals = {}
            seen_lines = {}
            try:
                for cells in reader:
                    row = dict(zip(header, (value.strip() for value in cells), strict=True))
                    name = row["Name"]
                    if not re.fullmatch(r"[#A-Za-z0-9_.-]{1,64}", name):
                        raise ValueError
                    if name not in orders:
                        orders[name] = _order_snapshot(row)
                        originals[name] = row
                        seen_lines[name] = set()
                    elif any(row[key] and row[key] != originals[name][key]
                             for key in header if key not in _LINE_COLUMNS):
                        raise ValueError
                    sku = identifier(row["Lineitem sku"], "Lineitem sku")
                    raw_qty = row["Lineitem quantity"]
                    if not re.fullmatch(r"[1-9][0-9]{0,11}", raw_qty):
                        raise ValueError
                    quantity = int(raw_qty)
                    source_line = row.get("Lineitem id", "")
                    if "Lineitem id" in row:
                        line_id = identifier(source_line, "Lineitem id")
                    else:
                        line_id = f"{sku}/{quantity}"
                    if line_id in seen_lines[name]:
                        raise ValueError
                    seen_lines[name].add(line_id)
                    orders[name]["lines"].append(dict(external_id=line_id, sku=sku, variant_id=None,
                                                      quantity=quantity, current_quantity=quantity))
            except (csv.Error, UnicodeError, InputError, KeyError, TypeError, ValueError):
                raise ContractError(f"CSV satırı {reader.line_num} geçersiz veya aynı sipariş için tutarsız.") from None
            if not orders:
                raise ContractError("CSV’de sipariş satırı bulunamadı.")
            for order in orders.values():
                order["lines"].sort(key=lambda line: line["external_id"])
                yield order
