"""Explicit local reference snapshots, isolated by source, store and period."""
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .engine import Order


def token(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def snapshot(orders: list[Order], start: str, end: str) -> dict:
    return dict(start=start, end=end, rows={
        token(o.order_id): [o.date.isoformat(), max(0, -o.contribution)] for o in orders
    })


def compare(reference: dict, orders: list[Order]) -> dict:
    previous = reference["rows"]
    matched = set()
    states = {}
    for order in orders:
        key = token(order.order_id)
        if key not in previous:
            if order.contribution < 0:
                states[order.order_id] = "unseen"
            continue
        day, loss = previous[key]
        if day != order.date.isoformat():
            continue
        matched.add(key)
        if order.contribution < 0:
            states[order.order_id] = "open" if loss else "new"
        elif loss:
            states[order.order_id] = "resolved"
    missing = sum(1 for key, (_, loss) in previous.items() if loss and key not in matched)
    return dict(start=reference["start"], end=reference["end"], states=states,
                missing=missing, matched=len(matched))


def track(root: Path, store: str, source: str, days: int, orders: list[Order],
          start: str, end: str, operation: str) -> dict:
    if not isinstance(store, str) or not store.strip() or len(store) > 64 or not store.isprintable():
        raise ValueError("Geçerli bir mağaza kodu girin.")
    scope = [store.strip(), source, days, orders[0].currency]
    path = root / (token(json.dumps(scope)) + ".json")
    if operation == "forget":
        path.unlink(missing_ok=True)
        return {"removed": True}
    if operation == "save":
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with NamedTemporaryFile(dir=root, delete=False, mode="w") as stream:
            temp = Path(stream.name)
            try:
                json.dump(snapshot(orders, start, end), stream)
                stream.close()
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
        return {"saved": True}
    if operation != "compare":
        raise ValueError("Geçersiz takip işlemi.")
    if not path.is_file():
        raise ValueError("Bu mağaza, kaynak ve dönem için kayıt yok.")
    try:
        if path.stat().st_size > 2_000_000:
            raise ValueError
        reference = json.loads(path.read_text())
        if not isinstance(reference, dict) or not isinstance(reference["rows"], dict):
            raise ValueError
        for entry in reference["rows"].values():
            if (not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[0], str)
                    or type(entry[1]) is not int or entry[1] < 0):
                raise ValueError
        return compare(reference, orders)
    except (TypeError, KeyError, AttributeError, ValueError, RecursionError):
        raise ValueError("Karşılaştırma kaydı okunamadı. Yeniden kaydedin.") from None
