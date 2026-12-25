"""Single access policy for interactive and command-line actions."""

from . import license_store
from .i18n import InputError
from .licensing import Status
from .plans import PRO_FEATURES, STANDARD_MODES


def is_pro(status: Status) -> bool:
    return status.key == "license_active" and status.license is not None


def require(feature: str) -> None:
    if feature in STANDARD_MODES:
        return
    if feature not in PRO_FEATURES or not is_pro(license_store.current()):
        raise InputError("license_required")
