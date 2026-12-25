"""Temporary signed credentials for integration tests. No application overrides."""

import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from collections.abc import Iterator

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from profitradar import license_store
from profitradar.licensing import License
from tools.issuer import issue


def credentials(public: Path, target: Path) -> None:
    key = Ed25519PrivateKey.generate()
    public.write_bytes(key.public_key().public_bytes_raw())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(issue(key, License("QA", date.min, date.max)))


@contextmanager
def active_license() -> Iterator[None]:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        public, target = root / "issuer.pub", root / "test.prlic"
        credentials(public, target)
        with patch.object(license_store, "PUBLIC_KEY", public), patch.object(
                license_store, "location", return_value=target):
            yield


def run_paid(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        project = Path(__file__).resolve().parents[1]
        shutil.copytree(project / "profitradar", root / "profitradar",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pub"))
        (root / "examples").symlink_to(project / "examples", target_is_directory=True)
        credentials(root / "profitradar/issuer.pub", root / ".nexvora/profitradar/license.prlic")
        kwargs["cwd"] = root
        return subprocess.run(command, env=dict(os.environ, HOME=directory), **kwargs)
