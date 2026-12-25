"""Prepare a Developer ID distribution. Apple upload requires an explicit flag."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar import APP_NAME, DISPLAY_VERSION
from profitradar.license_store import check, read_license
from tools.build_mac import CONFIG, DIST, ROOT, assets, build
from tools.check_pro_mac import check_pro
from tools.release_mac import validate

NAME = f"{APP_NAME}-{DISPLAY_VERSION}-macOS-arm64"
APPROVALS = ("pilot", "terms", "privacy", "third_party", "pro_policy")


def check_approvals(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != DISPLAY_VERSION:
        raise ValueError("Onay sürümü uyuşmuyor")
    missing = [key for key in APPROVALS if data.get(key) is not True]
    if missing:
        raise ValueError("Eksik ekip onayı: " + ", ".join(missing))


def preflight(identity: str, license_path: Path, approvals: Path) -> bytes:
    check_approvals(approvals)
    assets()
    public = ROOT / "profitradar/issuer.pub"
    if public.is_symlink() or not public.is_file() or public.stat().st_size != 32:
        raise ValueError("Yayıncı açık anahtarı gerekli")
    proof = read_license(license_path)
    if check(proof).key != "license_active":
        raise ValueError("Geçerli yayıncı test lisansı gerekli")
    identities = subprocess.check_output(["security", "find-identity", "-v", "-p", "codesigning"], text=True)
    if not identity.startswith("Developer ID Application: ") or f'"{identity}"' not in identities:
        raise ValueError("Developer ID Application kimliği bulunamadı")
    return proof


def verify_signed(app: Path, identity: str) -> None:
    validate(app, "commercial")
    details = subprocess.check_output(["codesign", "-dvvv", app], stderr=subprocess.STDOUT, text=True)
    if (f"Authority={identity}" not in details.splitlines() or "runtime" not in details
            or "Timestamp=" not in details):
        raise ValueError("Developer ID, güvenli zaman damgası veya hardened runtime eksik")


def submit(archive: Path, profile: str) -> str:
    response = subprocess.check_output(["xcrun", "notarytool", "submit", archive,
                                        "--keychain-profile", profile, "--wait",
                                        "--output-format", "json"], text=True)
    receipt = json.loads(response)
    if receipt.get("status") != "Accepted" or not receipt.get("id"):
        raise ValueError(f"Apple onayı alınmadı: {receipt.get('id', 'unknown')}")
    return receipt["id"]


def verify_ticket(app: Path) -> None:
    subprocess.run(["xcrun", "stapler", "validate", app], check=True)
    subprocess.run(["spctl", "--assess", "--type", "execute", "--verbose=2", app], check=True)


def package(identity: str, proof: bytes, profile: str | None) -> None:
    import shutil

    final = DIST / f"{NAME}.zip"
    if any(final.with_suffix(ext).exists() for ext in (".zip", ".json", ".sha256")):
        raise FileExistsError(final)
    with TemporaryDirectory(dir="/private/tmp") as workspace:
        root = Path(workspace)
        stage = root / NAME
        stage.mkdir()
        build(identity, root / "compiled")
        app = stage / f"{APP_NAME}.app"
        (root / "compiled" / app.name).rename(app)
        verify_signed(app, identity)
        subprocess.run([app / "Contents/MacOS" / APP_NAME, "--self-check"], check=True, timeout=120)
        check_pro(app, proof)
        if profile is None:
            print("İmzalı derleme denendi. Apple'a gönderim yapılmadı.")
            return
        upload = root / "notary.zip"
        subprocess.run(["ditto", "-c", "-k", "--keepParent", app, upload], check=True)
        receipt = submit(upload, profile)
        subprocess.run(["xcrun", "stapler", "staple", app], check=True)
        verify_ticket(app)
        shutil.copyfile(CONFIG / "Commercial.txt", stage / "ReadMe.txt")
        controls = stage / "Controls"
        controls.mkdir()
        for source in assets():
            if source.name.startswith("control_"):
                shutil.copyfile(source, controls / source.name)
        archive = root / final.name
        subprocess.run(["ditto", "-c", "-k", "--keepParent", stage, archive], check=True)
        unpack = root / "verify"
        subprocess.run(["ditto", "-x", "-k", archive, unpack], check=True)
        extracted = unpack / NAME / app.name
        verify_signed(extracted, identity)
        verify_ticket(extracted)
        subprocess.run([extracted / "Contents/MacOS" / APP_NAME, "--self-check"],
                       cwd=unpack, check=True, timeout=120)
        check_pro(extracted, proof)
        DIST.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with final.open("xb") as output, archive.open("rb") as source:
            shutil.copyfileobj(source, output)
        if hashlib.sha256(final.read_bytes()).hexdigest() != digest:
            raise ValueError("Arşiv kopyası uyuşmuyor")
        final.with_suffix(".sha256").write_text(f"{digest}  {final.name}\n")
        record = dict(version=DISPLAY_VERSION, sha256=digest, notarization_id=receipt,
                      notarized=True, packaged_pro=True, second_mac="pending", published=False)
        final.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n")
        print(final)


def main() -> None:
    parser = argparse.ArgumentParser(description="ProfitRadar ticari dağıtım derlemesi")
    parser.add_argument("--identity", required=True)
    parser.add_argument("--test-license", required=True, type=Path)
    parser.add_argument("--approvals", required=True, type=Path)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--dry-build", action="store_true")
    actions.add_argument("--submit-to-apple", metavar="KEYCHAIN_PROFILE")
    args = parser.parse_args()
    try:
        proof = preflight(args.identity, args.test_license, args.approvals)
        if args.dry_build or args.submit_to_apple:
            package(args.identity, proof, args.submit_to_apple)
        else:
            print("Ön kontroller geçti. Derleme ve gönderim yapılmadı.")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
