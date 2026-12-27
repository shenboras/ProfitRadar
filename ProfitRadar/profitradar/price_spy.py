"""Scoped comparisons from explicitly permitted, user-supplied price observations."""
import argparse
from contextlib import closing
import csv
from datetime import UTC, datetime
import io
from pathlib import Path
import sqlite3

from .contracts import ContractError, currency_of, day, identifier
from .inputs import MAX_BYTES, regular_file
from .reader import PRECISION, parse_amount
from .tenant_pilot import TenantPilot

HEADER = ("source_id", "competitor", "variant_id", "currency", "price", "observed_at",
          "price_basis", "source_ref")
BASIS = "net_ex_tax_item"
STALE_DAYS = 7
_SCHEMA = """
CREATE TABLE IF NOT EXISTS price_source (
    tenant TEXT NOT NULL, store TEXT NOT NULL, source_id TEXT NOT NULL,
    PRIMARY KEY (tenant, store, source_id)
);
CREATE TABLE IF NOT EXISTS price_observation (
    tenant TEXT NOT NULL, store TEXT NOT NULL, source_id TEXT NOT NULL,
    competitor TEXT NOT NULL, variant TEXT NOT NULL, currency TEXT NOT NULL,
    observed_at TEXT NOT NULL, price TEXT NOT NULL, source_ref TEXT NOT NULL,
    PRIMARY KEY (tenant,store,source_id,competitor,variant,currency,observed_at)
);
"""


class PriceSpy(TenantPilot):
    """A trusted local operator provisions sources and imports CSV files."""

    def __init__(self, database):
        super().__init__(database)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def set_source(self, actor, tenant, store, source_id, *, allowed):
        scope = tenant, store, identifier(source_id, "source_id")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            if allowed:
                db.execute("INSERT OR IGNORE INTO price_source VALUES (?,?,?)", scope)
            else:
                db.execute("DELETE FROM price_source WHERE tenant=? AND store=? AND source_id=?", scope)

    def import_csv(self, actor, tenant, store, content):
        if not isinstance(content, bytes) or not 0 < len(content) <= MAX_BYTES:
            raise ContractError("price_csv_size")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._authorize(db, actor, tenant, store)
            try:
                stream = io.StringIO(content.decode("utf-8-sig"), newline="")
                reader = csv.reader(stream, strict=True)
                if tuple(next(reader, ())) != HEADER:
                    raise ContractError("price_csv_header")
                created = repeated = 0
                for row in reader:
                    if len(row) != len(HEADER):
                        raise ContractError(f"price_csv_width:{reader.line_num}")
                    if self._insert(db, tenant, store, dict(zip(HEADER, row))):
                        created += 1
                    else:
                        repeated += 1
            except (csv.Error, UnicodeDecodeError) as error:
                raise ContractError("price_csv_invalid") from error
            return dict(created=created, repeated=repeated)

    @staticmethod
    def _insert(db, tenant, store, row):
        source, competitor, variant, reference = (
            identifier(row[field], field) for field in ("source_id", "competitor", "variant_id", "source_ref")
        )
        if db.execute("SELECT 1 FROM price_source WHERE tenant=? AND store=? AND source_id=?",
                      (tenant, store, source)).fetchone() is None:
            raise PermissionError("price_source_not_permitted")
        currency = currency_of(row, "price_observation")
        if row["price_basis"] != BASIS:
            raise ContractError("price_basis: expected net_ex_tax_item")
        try:
            observed = datetime.fromisoformat(row["observed_at"])
            if "T" not in row["observed_at"] or observed.utcoffset() is None:
                raise ValueError
            observed = observed.astimezone(UTC)
        except (ValueError, OverflowError) as error:
            raise ContractError("observed_at: expected timestamp with timezone") from error
        if observed > datetime.now(UTC):
            raise ContractError("observed_at: future observation")
        price = str(parse_amount(row["price"], PRECISION[currency], "price"))
        key = tenant, store, source, competitor, variant, currency, observed.isoformat(timespec="microseconds")
        old = db.execute(
            "SELECT price,source_ref FROM price_observation WHERE tenant=? AND store=? AND source_id=? "
            "AND competitor=? AND variant=? AND currency=? AND observed_at=?", key,
        ).fetchone()
        if old is not None:
            if (old["price"], old["source_ref"]) != (price, reference):
                raise ContractError("conflicting_price_observation")
            return False
        db.execute("INSERT INTO price_observation VALUES (?,?,?,?,?,?,?,?,?)", (*key, price, reference))
        return True


def compare_prices(database, actor, tenant, store, scenario, effective_on):
    """Read the most recent permitted observation per source and competitor."""
    since = day(effective_on, "effective_on")
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        TenantPilot._authorize(db, actor, tenant, store)
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='price_observation'").fetchone():
            return []
        rows = db.execute(
            "SELECT p.* FROM price_observation p JOIN price_source s USING (tenant,store,source_id) "
            "WHERE p.tenant=? AND p.store=? AND p.variant=? AND p.currency=? AND p.observed_at<=? "
            "ORDER BY p.observed_at DESC, p.source_id, p.competitor",
            (tenant, store, scenario["variant_id"], scenario["currency"], since.isoformat() + "T23:59:59.999999+00:00"),
        )
        result = []
        seen = set()
        for row in rows:
            key = row["source_id"], row["competitor"]
            if key in seen:
                continue
            seen.add(key)
            age = (since - datetime.fromisoformat(row["observed_at"]).date()).days
            price = int(row["price"])
            result.append(dict(
                source_id=row["source_id"], competitor=row["competitor"], observed_at=row["observed_at"],
                source_ref=row["source_ref"], price=row["price"], age_days=age, stale=age > STALE_DAYS,
                versus_break_even=str(price - int(scenario["break_even"]["price"])),
                versus_target=str(price - int(scenario["target"]["price"])),
            ))
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="PriceSpy izinli kaynak ve CSV aktarımı.")
    parser.add_argument("database", type=Path)
    for field in ("actor", "tenant", "store"):
        parser.add_argument(field)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("allow", "revoke"):
        commands.add_parser(name).add_argument("source_id")
    commands.add_parser("import").add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        service = PriceSpy(args.database)
        scope = args.actor, args.tenant, args.store
        if args.command == "import":
            with regular_file(args.file) as source:
                counts = service.import_csv(*scope, source.read(MAX_BYTES + 1))
            print(f'{counts["created"]} yeni gözlem, {counts["repeated"]} tekrar.')
        else:
            service.set_source(*scope, args.source_id, allowed=args.command == "allow")
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
