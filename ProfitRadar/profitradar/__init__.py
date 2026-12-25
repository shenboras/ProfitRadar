"""Nexvora ProfitRadar application metadata."""

import plistlib
import sys
from pathlib import Path

__version__ = "1.0.0"
APP_NAME = "ProfitRadar"
BUNDLE_ID = "com.nexvora.profitradar"
BUILD_NUMBER = "3"
DISPLAY_VERSION = __version__


def distribution() -> str:
    if getattr(sys, "frozen", False):
        info = Path(sys.executable).parent.parent / "Info.plist"
        if info.is_file():
            return plistlib.loads(info.read_bytes()).get("NexvoraChannel", "local")
    return "local"
