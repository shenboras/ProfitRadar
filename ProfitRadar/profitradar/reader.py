import csv
from datetime import date
from pathlib import Path
from typing import TextIO

from .i18n import InputError
from .inputs import MAX_ID, Records, csv_file
from .engine import Order

PRECISION = dict.fromkeys(
    "EUR TRY USD GBP BGN CHF CAD AUD NZD PLN SEK NOK DKK CZK HUF RON CNY INR AED SAR BRL MXN".split(), 2
)
PRECISION.update(JPY=0, KRW=0, KWD=3, BHD=3)
AMOUNTS = ("sales", "shipping_income", "refund", "product_cost", "shipping_cost",
           "fees", "ads", "other_cost")
HEADER = ["order_id", "date", "currency", *AMOUNTS]


def parse_amount(value: str, digits: int, field: str) -> int:
    if len(value) > 32:
        raise InputError("field_limit", field, 32)
    if not value:
        raise InputError("empty", field)
    if value.startswith("-"):
        raise InputError("negative", field)
    whole, dot, fraction = value.partition(".")
    if not value.isascii() or not whole.isdecimal() or (dot and not fraction.isdecimal()):
        raise InputError("number", field)
    if len(fraction) > digits:
        raise InputError("digits", field, digits)
    if not dot:
        return int(whole) * (10 ** digits)
    return int(whole + fraction.ljust(digits, "0"))


def parse_row(row: list[str]) -> Order:
    if len(row) != len(HEADER):
        raise InputError("width", len(HEADER), len(row))
    order_id, day, currency, *values = (cell.strip() for cell in row)
    if len(order_id) > MAX_ID:
        raise InputError("field_limit", "order_id", MAX_ID)
    if not order_id or not order_id.isprintable():
        raise InputError("order_id")
    try:
        parsed = date.fromisoformat(day)
        if day != parsed.isoformat():
            raise ValueError
    except ValueError:
        raise InputError("date") from None
    if currency not in PRECISION:
        raise InputError("unsupported", repr(currency))
    digits = PRECISION[currency]
    amounts = [
        parse_amount(value, digits, field)
        for field, value in zip(AMOUNTS, values, strict=True)
    ]
    order = Order(order_id, parsed, currency, *amounts)
    if order.net_sales < 0:
        raise InputError("limit")
    return order


def read_orders(stream: TextIO) -> list[Order]:
    reader = Records(stream)
    orders = []
    seen = set()
    try:
        if next(reader, None) != HEADER:
            raise InputError("header", ','.join(HEADER))
        for row in reader:
            order = parse_row(row)
            if order.order_id in seen:
                raise InputError("duplicate", order.order_id)
            seen.add(order.order_id)
            orders.append(order)
    except UnicodeDecodeError:
        raise InputError("encoding") from None
    except (csv.Error, ValueError) as error:
        raise InputError("row", max(1, reader.line_num), error) from error
    if not orders:
        raise InputError("no_orders")
    return orders


def load_orders(path: Path) -> list[Order]:
    with csv_file(path) as stream:
        return read_orders(stream)
