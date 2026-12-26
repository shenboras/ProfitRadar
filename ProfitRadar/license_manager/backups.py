"""Encrypted macOS snapshots. Recovery never edits a live workspace."""

import hashlib
import os
import shutil
import sqlite3
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from uuid import uuid4


from license_manager.service import Workspace, save
from profitradar.licensing import verify

KEY = "issuer.pem"
PUBLIC = "issuer.pub"
DATABASE = "issuer.sales.sqlite3"
FILES = (KEY, PUBLIC, DATABASE)


def history(folder: Path) -> list[Path]:
    return sorted((p for p in folder.glob("ProfitRadar-*.dmg")
                   if not p.is_symlink() and p.is_file()), reverse=True)


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_hash(path: Path) -> None:
    sidecar = path.with_suffix(".sha256")
    if path.is_symlink() or sidecar.is_symlink() or not sidecar.is_file():
        raise ValueError("Güvenilir bir SHA-256 dosyası gerekli.")
    if sidecar.read_text().strip() != f"{checksum(path)}  {path.name}":
        raise ValueError("Yedek bütünlük kontrolünü geçemedi.")


def disk(password: bytes, *args: str | Path) -> None:
    if not password or b"\0" in password:
        raise ValueError("Yedek parolası gerekli.")
    result = subprocess.run(["/usr/bin/hdiutil", *args, "-stdinpass"],
                            input=password + b"\0", capture_output=True)
    if result.returncode:
        raise ValueError("Disk görüntüsü açılamadı veya oluşturulamadı. Parolayı ve disk alanını kontrol edin.")


def extract(image: Path, password: bytes, output: Path) -> None:
    check_hash(image)
    mount = Path(mkdtemp(dir="/private/tmp"))
    try:
        disk(password, "attach", "-readonly", "-nobrowse", "-noautoopen",
             "-mountpoint", mount, image)
        try:
            for name in FILES:
                source = mount / name
                if source.is_symlink() or not source.is_file():
                    raise ValueError("Yedek dosyaları eksik veya geçersiz.")
                shutil.copyfile(source, output / name)
                (output / name).chmod(0o600)
        finally:
            if subprocess.run(["/usr/bin/hdiutil", "detach", mount], capture_output=True).returncode:
                raise OSError(f"Disk görüntüsünü Finder üzerinden çıkarın: {mount}")
    finally:
        if mount.exists() and not os.path.ismount(mount):
            mount.rmdir()


def validate(folder: Path, public: bytes) -> tuple[int, int]:
    if (folder / PUBLIC).read_bytes() != public:
        raise ValueError("Yayıncı anahtarı eşleşmedi.")
    uri = (folder / DATABASE).resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Satış veritabanı bozuk.")
        customers = db.execute("SELECT count(customer) FROM manager_customers").fetchone()[0]
        count = 0
        for issuer, data, owner, start, end, offer in db.execute(
                "SELECT issuer,signed,owner,start,expiry,offer FROM sales"):
            license = verify(data, public).license
            if issuer != public or not license or (
                    license.owner, license.start.isoformat(), license.end.isoformat(),
                    license.offer) != (owner, start, end, offer):
                raise ValueError("Satış kaydının imzası veya lisans bilgileri geçersiz.")
            count += 1
        return customers, count


def create(workspace: Workspace, password: bytes, folder: Path) -> Path:
    if len(password.decode().strip()) < 16 or len(password) > 120:
        raise ValueError("Yedek parolası en az 16 karakter, en fazla 120 bayt olmalı.")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink() or folder.stat().st_mode & 0o077:
        raise ValueError("Yedek klasörü yalnızca hesabınıza açık olmalı.")
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%SZ")
    name = f"ProfitRadar-{stamp}-{uuid4().hex[:8]}.dmg"
    with TemporaryDirectory(dir="/private/tmp") as temp:
        root = Path(temp)
        source, test = root / "source", root / "test"
        source.mkdir()
        test.mkdir()
        save(source / KEY, workspace.encrypted_key)
        save(source / PUBLIC, workspace.public)
        workspace.backup(source / DATABASE)
        validate(source, workspace.public)
        image = root / name
        disk(password, "create", "-srcfolder", source, "-volname", "Nexvora Backup",
             "-fs", "HFS+", "-encryption", "AES-256", image)
        digest = f"{checksum(image)}  {name}\n".encode()
        save(image.with_suffix(".sha256"), digest)
        extract(image, password, test)
        if any(checksum(source / n) != checksum(test / n) for n in FILES):
            raise ValueError("Yedek içeriği doğrulanamadı.")
        target = folder / name
        with image.open("rb") as src, target.open("xb") as dest:
            os.fchmod(dest.fileno(), 0o600)
            shutil.copyfileobj(src, dest)
            dest.flush()
            os.fsync(dest.fileno())
        save(target.with_suffix(".sha256"), digest)
        check_hash(target)
        return target


def restore(image: Path, password: bytes, key_password: bytes, parent: Path,
            expected: bytes | None = None) -> Path:
    with TemporaryDirectory(dir="/private/tmp") as temp:
        source = Path(temp)
        extract(image, password, source)
        from tools.issuer import unlock
        public = unlock(source / KEY, key_password).public_key().public_bytes_raw()
        if expected is not None and public != expected:
            raise ValueError("Yedek açık oturumdaki yayıncıya ait değil.")
        validate(source, public)
        target = Path(mkdtemp(prefix="Nexvora-Recovery-", dir=parent))
        try:
            for name in FILES:
                shutil.copyfile(source / name, target / name)
                (target / name).chmod(0o600)
                if checksum(target / name) != checksum(source / name):
                    raise OSError("Kopyalama doğrulanamadı.")
            return target
        except Exception:
            shutil.rmtree(target)
            raise
