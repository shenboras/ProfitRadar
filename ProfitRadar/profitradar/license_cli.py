"""Manage the current user's offline license without loading report inputs."""

import argparse
import sys
from pathlib import Path

from . import DISPLAY_VERSION
from . import license_store as store
from .i18n import LANGUAGES, describe


def main() -> int:
    parser = argparse.ArgumentParser(description="ProfitRadar lisans yönetimi")
    parser.add_argument("--version", action="version", version=f"ProfitRadar {DISPLAY_VERSION}")
    parser.add_argument("--lang", choices=LANGUAGES, default="tr")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status")
    actions.add_parser("plans")
    actions.add_parser("activate").add_argument("path", type=Path)
    actions.add_parser("remove")
    args = parser.parse_args()
    if args.action == "plans":
        print(store.plans_text(args.lang))
        return 0
    try:
        if args.action == "activate":
            status = store.activate(args.path)
        else:
            if args.action == "remove":
                store.remove()
            status = store.current()
        print(store.describe_status(status, args.lang))
        return 0 if status.key in ("license_free", "license_active") else 1
    except (ValueError, OSError) as error:
        print(describe(error, args.lang), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
