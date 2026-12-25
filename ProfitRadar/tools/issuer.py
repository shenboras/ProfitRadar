"""Issuer-only tool. Never distribute the private key with the application."""

import argparse
import os
from datetime import date
from getpass import getpass
from pathlib import Path

from cryptography.hazmat.primitives import serialization as pem
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from profitradar.licensing import License


def create_key(path: Path, password: bytes) -> None:
    if len(password) < 12:
        raise ValueError("En az 12 baytlık bir parola gerekli")
    key = Ed25519PrivateKey.generate()
    data = key.private_bytes(pem.Encoding.PEM, pem.PrivateFormat.PKCS8,
                             pem.BestAvailableEncryption(password))
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
        stream.write(data)


def unlock(path: Path, password: bytes) -> Ed25519PrivateKey:
    key = pem.load_pem_private_key(path.read_bytes(), password)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Ed25519 anahtarı gerekli")
    return key


def issue(key: Ed25519PrivateKey, license: License) -> bytes:
    payload = license.payload()
    return key.sign(payload) + payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Nexvora ProfitRadar lisans yönetimi")
    parser.add_argument("action", choices=["init", "public", "issue"])
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--owner")
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    args = parser.parse_args()
    if args.action == "issue" and not (args.owner and args.start and args.end):
        parser.error("--owner, --start ve --end gerekli")
    if args.action != "init":
        suffix = ".pub" if args.action == "public" else ".prlic"
        if not args.out or args.out.suffix != suffix:
            parser.error(f"--out için {suffix} gerekli")
    try:
        password = getpass("İmza anahtarı parolası: ").encode()
        if args.action == "init":
            if password != getpass("Parolayı doğrulayın: ").encode():
                parser.error("Parolalar uyuşmuyor")
            create_key(args.key, password)
            return
        key = unlock(args.key, password)
        if args.action == "public":
            data = key.public_key().public_bytes_raw()
        else:
            data = issue(key, License(args.owner, args.start, args.end))
        with args.out.open("xb") as stream:
            stream.write(data)
    except (OSError, ValueError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
