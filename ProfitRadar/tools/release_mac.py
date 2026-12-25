"""Produce and test a local candidate, never publish it."""

import hashlib
import json
import plistlib
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar import APP_NAME, BUNDLE_ID, BUILD_NUMBER, DISPLAY_VERSION, __version__
from tools.build_mac import CONFIG, DIST, ROOT, assets, sign_local


def validate(app: Path, channel: str = "local") -> None:
    from PyInstaller.archive.readers import CArchiveReader

    content = app / "Contents"
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    plist = plistlib.loads((content / "Info.plist").read_bytes())
    if plist["CFBundleIdentifier"] != BUNDLE_ID or plist["CFBundleShortVersionString"] != __version__:
        raise ValueError("Bundle metadata mismatch")
    if plist.get("NexvoraChannel") != channel or plist["CFBundleVersion"] != BUILD_NUMBER:
        raise ValueError("Wrong build number or distribution channel")
    resources = content / "Resources"
    notices = (resources / "ThirdPartyNotices.txt").read_text()
    for package in ("openpyxl", "et_xmlfile"):
        if not any(line.startswith(package + " ") for line in notices.splitlines()):
            raise ValueError("Missing dependency notice: " + package)
    samples = resources / "examples"
    approved = assets()
    if set(samples.iterdir()) != {samples / p.name for p in approved}:
        raise ValueError("Unexpected example data")
    for source in approved:
        if source.read_bytes() != (samples / source.name).read_bytes():
            raise ValueError("Example data mismatch")
    for item in app.rglob("*"):
        if item.is_symlink() and not item.resolve(strict=True).is_relative_to(app.resolve()):
            raise ValueError("External bundle link")
        if item.suffix.lower() in {".pem", ".prlic", ".p12", ".key"} or item.name == "issuer.py":
            raise ValueError("Private material in bundle")
    archive = CArchiveReader(str(content / "MacOS" / APP_NAME))
    modules = archive.open_embedded_archive("PYZ.pyz").toc
    if "tools.issuer" in modules or "profitradar.selfcheck" not in modules:
        raise ValueError("Unexpected module inventory")
    key = ROOT / "profitradar" / "issuer.pub"
    embedded = resources / "profitradar" / "issuer.pub"
    if key.exists() != embedded.exists() or (key.exists() and key.read_bytes() != embedded.read_bytes()):
        raise ValueError("Issuer key mismatch")


def release() -> None:
    name = f"{APP_NAME}-{DISPLAY_VERSION}-b{BUILD_NUMBER}-local-macOS-arm64"
    destination = DIST / (name + ".zip")
    if destination.exists():
        raise FileExistsError(destination)
    with TemporaryDirectory(dir="/private/tmp") as temp:
        folder = Path(temp)
        stage = folder / name
        stage.mkdir()
        app = stage / f"{APP_NAME}.app"
        subprocess.run(["ditto", "--norsrc", "--noextattr", DIST / app.name, app], check=True)
        sign_local(app)
        validate(app)
        shutil.copyfile(CONFIG / "ReadMe.txt", stage / "ReadMe.txt")
        controls = stage / "Controls"
        controls.mkdir()
        for source in assets():
            if source.name.startswith("control_"):
                shutil.copyfile(source, controls / source.name)
        archive = folder / destination.name
        subprocess.run(["ditto", "-c", "-k", "--keepParent", "--norsrc", "--noextattr",
                        stage, archive], check=True)
        unpack = folder / "verify"
        subprocess.run(["ditto", "-x", "-k", archive, unpack], check=True)
        candidate = unpack / name / app.name
        validate(candidate)
        subprocess.run([candidate / "Contents" / "MacOS" / APP_NAME, "--self-check"],
                       cwd=unpack, check=True, timeout=120)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with destination.open("xb") as output, archive.open("rb") as source:
            shutil.copyfileobj(source, output)
        if hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
            raise ValueError("Archive copy mismatch")
        destination.with_suffix(".sha256").write_text(f"{digest}  {destination.name}\n")
        evidence = {
            "channel": "local", "version": DISPLAY_VERSION, "arch": "arm64", "sha256": digest,
            "signature": "ad-hoc", "notarized": False,
            "issuer_configured": (ROOT / "profitradar" / "issuer.pub").exists(),
            "archive_verified": True, "packaged_self_check": "passed",
            "market_release": False,
        }
        destination.with_suffix(".json").write_text(json.dumps(evidence, indent=2) + "\n")
        print(destination)


if __name__ == "__main__":
    release()
