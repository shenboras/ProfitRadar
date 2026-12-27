"""Immutable cost and expense entries for gaps in Shopify order contribution."""

from collections import defaultdict
from datetime import UTC, datetime
import json
from zoneinfo import ZoneInfo

from .contracts import ContractError, day, effective_unit_cost, identifier
from .costs import Expenses
from .finance_revisions import FinanceRevisions
from .i18n import InputError
from .reader import PRECISION, parse_amount
from .shopify_order_contribution import business_day, cost_key, order_expense_block, with_manual_costs

_SCHEMA = """
CREATE TABLE IF NOT EXISTS shopify_manual_cost (
    tenant TEXT NOT NULL, store TEXT NOT NULL, shop TEXT NOT NULL,
    sku TEXT NOT NULL, currency TEXT NOT NULL, valid_from TEXT NOT NULL,
    minor_units TEXT NOT NULL, actor TEXT NOT NULL, order_gid TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY (tenant,store,shop,sku,currency,valid_from)
);
CREATE TABLE IF NOT EXISTS shopify_manual_expense (
    tenant TEXT NOT NULL, store TEXT NOT NULL, shop TEXT NOT NULL, order_gid TEXT NOT NULL,
    currency TEXT NOT NULL, shipping_cost TEXT NOT NULL, fees TEXT NOT NULL, ads TEXT NOT NULL,
    other_cost TEXT NOT NULL, actor TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY (tenant,store,shop,order_gid)
);
"""
EXPENSE_FIELDS = (
    ("shipping_cost", "Kargo gideri"), ("fees", "Komisyon gideri"),
    ("ads", "Reklam gideri"), ("other_cost", "Diğer giderler"),
)


class ShopifyManualCosts(FinanceRevisions):
    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    @staticmethod
    def _versions(db, tenant, store, shop):
        versions = defaultdict(list)
        for row in db.execute("SELECT sku,currency,valid_from,minor_units FROM shopify_manual_cost "
                              "WHERE tenant=? AND store=? AND shop=? ORDER BY valid_from", (tenant, store, shop)):
            versions[row["sku"], row["currency"]].append((day(row["valid_from"], "valid_from"), int(row["minor_units"])))
        return versions

    def versions(self, actor, tenant, store, shop):
        with self._connect() as db:
            db.execute("BEGIN")
            self._authorize(db, actor, tenant, store)
            return self._versions(db, tenant, store, shop)

    def can_record(self, actor, tenant, store):
        with self._connect() as db:
            try:
                self._authorize_cost(db, actor, tenant, store)
            except PermissionError:
                return False
            return True

    @staticmethod
    def _order(db, key):
        row = db.execute("SELECT snapshot FROM shopify_test_order WHERE tenant=? AND store=? AND shop=? AND gid=?",
                         key).fetchone()
        if row is None:
            raise LookupError("shopify_order_unavailable")
        return json.loads(row["snapshot"])

    @staticmethod
    def _expense(row):
        amounts = (int(row[field]) for field, _ in EXPENSE_FIELDS)
        return Expenses(row["currency"], *amounts, refund=0, recovered_cost=0)

    def expenses(self, actor, tenant, store, shop):
        with self._connect() as db:
            db.execute("BEGIN")
            self._authorize(db, actor, tenant, store)
            return {row["order_gid"]: self._expense(row) for row in db.execute(
                "SELECT * FROM shopify_manual_expense WHERE tenant=? AND store=? AND shop=?", (tenant, store, shop)
            )}

    def record_expenses(self, actor, tenant, store, shop, *, order_gid, amounts, imported):
        order_id = identifier(order_gid, "order_id")
        key = tenant, store, shop, order_id
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_cost(db, actor, tenant, store)
            order = self._order(db, key)
            blocked = order_expense_block(order)
            if blocked:
                raise ContractError(blocked)
            currency = order["totals"]["current_total"]["currency"]
            values = []
            for field, label in EXPENSE_FIELDS:
                value = amounts.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise ContractError(f"{label} boş bırakılamaz. Gider yoksa 0 girin.")
                try:
                    values.append(parse_amount(value.strip().replace(",", "."), PRECISION[currency], field))
                except InputError as error:
                    raise ContractError(f"{label} için geçerli bir {currency} tutarı girin.") from error
            if order_id in imported:
                raise ContractError("Siparişin giderleri CSV’de zaten kayıtlı.")
            existing = db.execute("SELECT * FROM shopify_manual_expense WHERE tenant=? AND store=? AND shop=? "
                                  "AND order_gid=?", key).fetchone()
            if existing is not None:
                if self._expense(existing) == Expenses(currency, *values, refund=0, recovered_cost=0):
                    return False
                raise ContractError("Siparişin giderleri zaten kayıtlı.")
            db.execute("INSERT INTO shopify_manual_expense VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (*key, currency, *(str(value) for value in values), actor, datetime.now(UTC).isoformat()))
            return True

    def record(self, actor, tenant, store, shop, *, order_gid, line_gid, valid_from, unit_cost, base, timezone):
        order_id = identifier(order_gid, "order_id")
        line_id = identifier(line_gid, "line_id")
        start = day(valid_from, "valid_from")
        if not isinstance(unit_cost, str):
            raise ContractError("Birim maliyeti sayı olarak girin.")
        currency_scope = tenant, store, shop
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize_cost(db, actor, tenant, store)
            order = self._order(db, (*currency_scope, order_id))
            line = next((item for item in order["lines"] if item["external_id"] == line_id), None)
            if line is None:
                raise LookupError("shopify_order_line_unavailable")
            order_day = business_day(order, ZoneInfo(timezone))
            if start > order_day:
                raise ContractError("Yürürlük tarihi seçilen sipariş gününden sonra olamaz.")
            currency = order["totals"]["current_total"]["currency"]
            cents = parse_amount(unit_cost.strip().replace(",", "."), PRECISION[currency], "unit_cost")
            versions = self._versions(db, *currency_scope)
            index = with_manual_costs(base, versions)
            key = cost_key(index, line, currency)
            if not key[0]:
                raise ContractError("Sipariş kaleminin SKU veya varyant kimliği eksik.")
            for existing, amount in versions.get(key, ()):
                if existing == start:
                    if amount == cents:
                        return False
                    raise ContractError("Bu SKU ve tarihte kayıtlı maliyet farklı.")
            if any(effective_unit_cost(index, key, check_day) is not None for check_day in (start, order_day)):
                raise ContractError("Seçilen tarih aralığında zaten geçerli maliyet var.")
            candidate = sorted([*versions.get(key, ()), (start, cents)])
            proposed = with_manual_costs(base, versions | {key: candidate})
            if effective_unit_cost(proposed, key, order_day) != cents:
                raise ContractError("Bu başlangıç tarihi sipariş gününü kapsamıyor.")
            db.execute("INSERT INTO shopify_manual_cost VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (*currency_scope, *key, start.isoformat(), str(cents), actor, order_id,
                        datetime.now(UTC).isoformat()))
            return True
