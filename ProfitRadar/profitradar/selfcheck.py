"""Exercise the installed app using only bundled examples and temporary outputs."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .export import save_reports
from .i18n import LANGUAGES
from .reconcile import check_file
from .reports import EXAMPLES, FIELDS, calculate, examples


def check_package() -> None:
    import tkinter as tk
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from openpyxl import load_workbook
    from .gui import Dashboard

    Ed25519PublicKey.from_public_bytes(bytes(32))
    root = tk.Tk()
    root.withdraw()
    app = Dashboard(root)
    try:
        with TemporaryDirectory() as folder:
            for mode in FIELDS:
                result = calculate(mode, examples(mode))
                source = "standard" if mode in ("standard", "ads") else "shopify"
                if check_file(result, mode, EXAMPLES / f"control_{source}.csv"):
                    raise RuntimeError(f"Totals failed: {mode}")
                app.mode = mode
                app.results = result
                for lang in LANGUAGES:
                    app.language(lang)
                    root.update()
                    paths = {kind: Path(folder) / f"{mode}-{lang}.{kind}" for kind in ("xlsx", "pdf")}
                    save_reports(result, mode, lang, paths)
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
