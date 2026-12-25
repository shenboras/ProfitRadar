"""Build an isolated local Apple Silicon release candidate."""

import hashlib
import os
import platform
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path

from profitradar import APP_NAME, BUNDLE_ID, BUILD_NUMBER, DISPLAY_VERSION, __version__

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "packaging_macos"
WORK = ROOT / "build" / DISPLAY_VERSION / BUILD_NUMBER
DIST = ROOT / "dist" / DISPLAY_VERSION / BUILD_NUMBER


def assets() -> list[Path]:
    files = []
    for line in (CONFIG / "examples.sha256").read_text().splitlines():
        digest, name = line.split()
        path = ROOT / name
        if (path.parent != ROOT / "examples" or path.suffix != ".csv" or path.is_symlink()
                or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
            raise ValueError(f"Unapproved sample: {name}")
        files.append(path)
    return files


def notices() -> Path:
    target = WORK / "ThirdPartyNotices.txt"
    with target.open("w", encoding="utf-8") as out:
        print("Nexvora ProfitRadar | Python runtime and build dependencies", file=out)
        print(sys.copyright, file=out)
        license_file = Path(os.__file__).with_name("LICENSE.txt")
        if license_file.exists():
            print(license_file.read_text(), file=out)
        for dist in sorted(distributions(), key=lambda d: d.name.lower()):
            print(f"\n{dist.name} {dist.version}", file=out)
            for item in dist.files or ():
                if item.name.lower().startswith(("license", "licence", "copying", "notice")):
                    print(item.locate().read_text(errors="replace"), file=out)
    return target


def icon() -> Path:
    from PIL import Image, ImageDraw

    logo = Image.new("RGBA", (1024, 1024))
    draw = ImageDraw.Draw(logo)
    draw.rounded_rectangle((48, 48, 976, 976), radius=212, fill="#10263D")
    for radius in (340, 237, 134):
        draw.ellipse((512-radius, 512-radius, 512+radius, 512+radius), outline="#25516A", width=12)
    draw.polygon([(512, 512), (753, 271), (845, 443)], fill="#15565D")
    points = [(215, 675), (410, 480), (526, 596), (796, 326)]
    draw.line(points, fill="#6AE4C6", width=60, joint="curve")
    draw.polygon([(675, 296), (826, 296), (826, 447)], fill="#6AE4C6")
    draw.ellipse((359, 429, 461, 531), fill="#FFFFFF")
    path = WORK / "ProfitRadar.icns"
    logo.save(path)
    return path


def build(identity: str | None = None, destination: Path = DIST) -> None:
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise SystemExit("macOS arm64 required")
    if identity and not identity.startswith("Developer ID Application: "):
        raise ValueError("Developer ID Application identity required")
    WORK.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "-m", "PyInstaller", "--windowed", "--onedir",
               "--name", APP_NAME, "--osx-bundle-identifier", BUNDLE_ID,
               "--target-arch", "arm64", "--icon", str(icon()), "--specpath", str(WORK),
               "--distpath", str(destination), "--workpath", str(WORK / "cache"),
               "--paths", str(ROOT), "--add-data", f"{notices()}:.",
               "--exclude-module", "tools", "--exclude-module", "tests"]
    if identity:
        command.extend(["--codesign-identity", identity])
    for path in assets():
        command.extend(["--add-data", f"{path}:examples"])
    public = ROOT / "profitradar" / "issuer.pub"
    if public.exists():
        if public.is_symlink() or public.stat().st_size != 32:
            raise ValueError("Invalid public key file")
        command.extend(["--add-data", f"{public}:profitradar"])
    command.append(str(CONFIG / "launch.py"))
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(WORK / "config"))
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    app = destination / f"{APP_NAME}.app"
    plist = app / "Contents" / "Info.plist"
    for key, value in [("CFBundleShortVersionString", __version__), ("CFBundleVersion", BUILD_NUMBER)]:
        subprocess.run(["plutil", "-replace", key, "-string", value, str(plist)], check=True)
    channel = "commercial" if identity else "local"
    subprocess.run(["plutil", "-replace", "NexvoraChannel", "-string", channel, str(plist)], check=True)
    if identity:
        subprocess.run(["codesign", "--force", "--options", "runtime", "--timestamp",
                        "--sign", identity, str(app)], check=True)
    # Local signing happens in release_mac after staging outside synced folders.


def sign_local(app: Path) -> None:
    # Finder metadata can be added automatically to bundles on the Desktop.
    for item in [app, *app.rglob("*.framework")]:
        if not item.is_symlink() and b"com.apple.FinderInfo" in subprocess.check_output(["xattr", item]):
            subprocess.run(["xattr", "-d", "com.apple.FinderInfo", item], check=True)
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)


if __name__ == "__main__":
    build()
