"""Test an isolated app copy without changing the issuer key or user activation."""

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from profitradar import APP_NAME
from profitradar.licensing import License
from profitradar.plans import last_day
from tools.build_mac import DIST, sign_local
from tools.issuer import issue


def check_pro(app: Path, license_data: bytes) -> None:
    with TemporaryDirectory(dir="/private/tmp") as home:
        target = Path(home) / ".nexvora" / "profitradar" / "license.prlic"
        target.parent.mkdir(parents=True)
        target.write_bytes(license_data)
        subprocess.run([app / "Contents" / "MacOS" / APP_NAME, "--check-pro"],
                       env=dict(os.environ, HOME=home), cwd=home, timeout=60, check=True)


def check_isolated() -> None:
    with TemporaryDirectory(dir="/private/tmp") as temp:
        app = Path(temp) / f"{APP_NAME}.app"
        subprocess.run(["ditto", "--norsrc", "--noextattr", DIST / app.name, app], check=True)
        key = Ed25519PrivateKey.generate()
        public = app / "Contents/Resources/profitradar/issuer.pub"
        public.parent.mkdir(exist_ok=True)
        public.write_bytes(key.public_key().public_bytes_raw())
        # Mirror PyInstaller's data-directory link for an injected test resource.
        link = app / "Contents/Frameworks/profitradar"
        if not link.exists():
            link.symlink_to("../Resources/profitradar")
        sign_local(app)
        today = datetime.now(UTC).date()
        check_pro(app, issue(key, License("Nexvora QA", today, last_day("trial", today), "trial")))
        print("Isolated packaged Pro check passed")


if __name__ == "__main__":
    check_isolated()
