"""Offline verification. The application never needs the issuer's private key."""

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from .plans import OFFERS, last_day

PRODUCT = "nexvora.profitradar"
PUBLIC_KEY = Path(__file__).with_name("issuer.pub")
LIMIT = 4096


@dataclass(frozen=True)
class License:
    owner: str
    start: date
    end: date
    offer: str = "legacy"

    def __post_init__(self) -> None:
        if (not isinstance(self.owner, str) or not self.owner.isprintable()
                or not self.owner.strip() or len(self.owner) > 48 or self.start > self.end):
            raise ValueError("Invalid owner or license period")

        if self.offer != "legacy":
            if self.offer not in OFFERS:
                raise ValueError("Unknown offer")
            if self.offer != "renewal" and self.end != last_day(self.offer, self.start):
                raise ValueError("Invalid term")

    def payload(self) -> bytes:
        if self.offer != "legacy":
            return json.dumps({"product": PRODUCT, "version": 2, "plan": "pro",
                               "offer": self.offer, "owner": self.owner,
                               "start": self.start.isoformat(), "end": self.end.isoformat()},
                              sort_keys=True).encode()
        return json.dumps({"product": PRODUCT, "version": 1, "plan": "pro",
                           "owner": self.owner, "start": self.start.isoformat(),
                           "end": self.end.isoformat()}, sort_keys=True).encode()


@dataclass(frozen=True)
class Status:
    key: str
    license: License | None = None


def verify(data: bytes, public_key: bytes, today: date | None = None) -> Status:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        return Status("license_dependency")
    if not 64 < len(data) <= LIMIT:
        return Status("license_invalid")
    signature, payload = data[:64], data[64:]
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature, payload)
        fields = json.loads(payload)
        license = License(fields["owner"], date.fromisoformat(fields["start"]),
                          date.fromisoformat(fields["end"]), fields.get("offer", "legacy"))
        if payload != license.payload():
            return Status("license_invalid")
    except (InvalidSignature, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        return Status("license_invalid")
    day = today or datetime.now(UTC).date()
    if day < license.start:
        return Status("license_future", license)
    if day > license.end:
        return Status("license_expired", license)
    return Status("license_active", license)
