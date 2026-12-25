"""Exercise the installed app using only bundled examples and temporary outputs."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .export import _write_reports, save_reports
from .i18n import LANGUAGES
from .reconcile import _compare_result, load_controls
from .reports import EXAMPLES, FIELDS, _calculate, calculate, examples


def check_package() -> None:
    import tkinter as tk
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from openpyxl import load_workbook
    from .gui import Dashboard

    key = Ed25519PrivateKey.generate()
    key.public_key().verify(key.sign(b"self-check"), b"self-check")
    root = tk.Tk()
    root.withdraw()
    app = Dashboard(root)
    try:
        with TemporaryDirectory() as folder:
            for mode in FIELDS:
                result = _calculate(mode, examples(mode))
                source = "standard" if mode in ("standard", "ads") else "shopify"
                if _compare_result(result, mode, load_controls(EXAMPLES / f"control_{source}.csv")):
                    raise RuntimeError(f"Totals failed: {mode}")
                app.mode = mode
                app.results = result
                for lang in LANGUAGES:
                    app.language(lang)
                    root.update()
                    paths = {kind: Path(folder) / f"{mode}-{lang}.{kind}" for kind in ("xlsx", "pdf")}
                    _write_reports(result, mode, lang, paths)
                    book = load_workbook(paths["xlsx"], read_only=True)
                    try:
                        if book.sheetnames != (["EUR"] if source == "standard" else ["EUR", "USD"]):
                            raise RuntimeError("Unexpected Excel currencies")
                    finally:
                        book.close()
                    if not paths["pdf"].read_bytes().startswith(b"%PDF-"):
                        raise RuntimeError("Invalid PDF")
    finally:
        app.close()


def check_pro() -> None:
    """Read an already installed license. Never write to the license store."""
    from openpyxl import load_workbook
    from .license_store import require_owner

    from .reconcile import check_file

    owner = require_owner()
    for mode in ("products", "ads", "shopify_ads"):
        result = calculate(mode, examples(mode))
        source = "standard" if mode == "ads" else "shopify"
        if check_file(result, mode, EXAMPLES / f"control_{source}.csv"):
            raise RuntimeError(f"Pro reconciliation failed: {mode}")
    with TemporaryDirectory() as folder:
        paths = {kind: Path(folder) / f"check.{kind}" for kind in ("xlsx", "pdf")}
        save_reports(calculate("standard", examples("standard")), "standard", "tr", paths, branded=True)
        book = load_workbook(paths["xlsx"], read_only=True)
        try:
            if owner not in book.active["A2"].value or not paths["pdf"].read_bytes().startswith(b"%PDF-"):
                raise RuntimeError("Pro check failed")
        finally:
            book.close()
