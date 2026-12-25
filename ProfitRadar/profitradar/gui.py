"""Run the local desktop application with python3 -m profitradar.gui."""

import argparse
import tkinter as tk
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import DISPLAY_VERSION, distribution
from . import license_store as store
from .access import is_pro
from .plans import STANDARD_MODES
from .export import save_reports

from .i18n import InputError, LANGUAGES, describe, translate
from .products import Product
from .reconcile import Difference, check_file, describe_difference
from .reports import (AD_MODES, FIELDS, Results, ad_details, ad_metrics, calculate,
                      details, examples, metrics, money,
                      product_headers, product_values)

INK = "#152940"
MUTED = "#516580"
TEAL = "#08776B"
PAPER = "#F1F5F9"
WHITE = "#FFFFFF"


def label(parent: tk.Misc, text: str, size: int = 14, color: str = INK,
          bold: bool = False, **options: object) -> tk.Label:
    return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                    font=("Helvetica Neue", size, "bold" if bold else "normal"), **options)


class Dashboard:
    def __init__(self, root: tk.Tk, lang: str = "tr") -> None:
        self.root = root
        root.title(f"Nexvora  /  ProfitRadar  v{DISPLAY_VERSION}")
        root.geometry("1060x670")
        root.minsize(920, 610)
        root.configure(bg=PAPER)
        self.lang = lang
        self.branded = tk.BooleanVar(root, False)
        self.mode = "standard"
        self.files: dict[str, Path] = {}
        self.results: Results | None = None
        self.error: Exception | None = None
        self.index = 0
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending: Future[Results] | None = None
        self.saving: Future[None] | None = None
        self.checking: Future[list[Difference]] | None = None
        self.plan_timer = root.after(60000, self.refresh_plan)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.draw()

    def refresh_plan(self) -> None:
        status = store.current()
        if (status, store.expiration_notice(status, self.lang)) != self.plan_state:
            self.draw()
        self.plan_timer = self.root.after(60000, self.refresh_plan)

    def close(self) -> None:
        self.root.after_cancel(self.plan_timer)
        self.worker.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()

    def text(self, key: str) -> str:
        return translate(self.lang, key)

    def language(self, lang: str) -> None:
        self.lang = lang
        self.draw()

    def select_mode(self, mode: str) -> None:
        if mode not in STANDARD_MODES and not is_pro(store.current()):
            self.draw()
            self.license_dialog()
            return
        if mode != self.mode:
            self.mode = mode
            self.files.clear()
            self.reset()

    def reset(self) -> None:
        self.results = None
        self.error = None
        self.index = 0
        self.draw()

    def choose(self, field: str) -> None:
        path = filedialog.askopenfilename(parent=self.root, title=self.text(field),
                                          filetypes=[("CSV", "*.csv")])
        if path:
            self.files[field] = Path(path)
            self.reset()

    def clear_campaigns(self) -> None:
        self.files.pop("campaigns", None)
        self.reset()

    def demo(self) -> None:
        self.files = examples(self.mode)
        self.run()

    def run(self) -> None:
        self.pending_mode = self.mode
        self.pending = self.worker.submit(calculate, self.mode, self.files.copy())
        self.reset()
        self.root.after(30, self.finish)

    def finish(self) -> None:
        if self.pending is None:
            return
        if not self.pending.done():
            self.root.after(30, self.finish)
            return
        future, self.pending = self.pending, None
        try:
            result = future.result()
            if self.pending_mode == self.mode:
                self.results = result
        except (OSError, ValueError) as error:
            self.error = error
        self.draw()

    def check_totals(self) -> None:
        if not self.results or self.checking or self.saving:
            return
        if not is_pro(store.current()):
            self.license_dialog()
            return
        path = filedialog.askopenfilename(parent=self.root, title=self.text("control_csv"),
                                          filetypes=[("CSV", "*.csv")])
        if path:
            self.checking = self.worker.submit(check_file, self.results, self.mode, Path(path))
            self.draw()
            self.root.after(30, self.finish_check)

    def finish_check(self) -> None:
        if self.checking is None:
            return
        if not self.checking.done():
            self.root.after(30, self.finish_check)
            return
        future, self.checking = self.checking, None
        self.draw()
        title = self.text("reconcile")
        try:
            differences = future.result()
        except (OSError, ValueError) as error:
            messagebox.showerror(title, describe(error, self.lang), parent=self.root)
            return
        if differences:
            lines = [describe_difference(d, self.lang) for d in differences[:8]]
            if len(differences) > 8:
                lines.append(translate(self.lang, "more_diffs", len(differences) - 8))
            messagebox.showwarning(title, "\n".join(lines), parent=self.root)
        else:
            messagebox.showinfo(title, self.text("control_ok"), parent=self.root)

    def help_dialog(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title(self.text("help"))
        dialog.transient(self.root)
        dialog.grab_set()
        panel = tk.Frame(dialog, bg=WHITE, padx=25, pady=20)
        panel.pack()
        label(panel, f"ProfitRadar  {DISPLAY_VERSION}", 20, INK, True).pack(anchor="w")
        status = self.text(store.current().key)
        channel = self.text("commercial" if distribution() == "commercial" else "local_build")
        label(panel, f"{channel}  ·  {status}", 14, TEAL, True,
              wraplength=440, justify="left").pack(anchor="w", pady=(4, 12))
        for key in ("getting_started", "check_help", "scope_help", "local_help", "pro_help"):
            label(panel, self.text(key), 14, INK, justify="left",
                  wraplength=440).pack(anchor="w", pady=6)
        ttk.Button(panel, text=self.text("close"), command=dialog.destroy).pack(anchor="e", pady=(12, 0))
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def license_dialog(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title(self.text("license"))
        dialog.transient(self.root)
        dialog.grab_set()
        panel = ttk.Frame(dialog, padding=22)
        panel.pack()
        status = store.current()
        ttk.Label(panel, text=store.describe_status(status, self.lang),
                  justify="center", wraplength=350).pack(pady=10)
        ttk.Label(panel, text=store.plans_text(self.lang), wraplength=380,
                  justify="left").pack(pady=8)
        if status.key == "license_active":
            ttk.Checkbutton(panel, text=self.text("license_brand"),
                            variable=self.branded).pack(pady=8)
        else:
            self.branded.set(False)

        def change(remove: bool) -> None:
            try:
                if remove:
                    if not messagebox.askyesno(self.text("license"), self.text("license_confirm"),
                                               parent=dialog):
                        return
                    store.remove()
                else:
                    path = filedialog.askopenfilename(parent=dialog, filetypes=[("ProfitRadar", "*.prlic")])
                    if not path:
                        return
                    store.activate(Path(path))
            except (OSError, ValueError) as error:
                messagebox.showerror(self.text("license"), describe(error, self.lang), parent=dialog)
                return
            self.branded.set(False)
            dialog.destroy()
            self.draw()
            self.license_dialog()

        ttk.Button(panel, text=self.text("license_activate"),
                   command=lambda: change(False)).pack(fill="x", pady=4)
        if status.key != "license_free":
            ttk.Button(panel, text=self.text("license_remove"),
                       command=lambda: change(True)).pack(fill="x", pady=4)

    def export_report(self, kind: str) -> None:
        if not self.results or self.saving:
            return
        if not is_pro(store.current()):
            self.license_dialog()
            return
        selected = filedialog.asksaveasfilename(
            parent=self.root, defaultextension="." + kind,
            initialfile=f"ProfitRadar-{self.mode}-{self.lang}.{kind}",
            filetypes=[(kind.upper(), "*." + kind)], confirmoverwrite=True)
        if not selected:
            return
        path = Path(selected)
        try:
            if any(path.resolve() == source.resolve() for source in self.files.values()):
                raise InputError("source_path")
            self.saving = self.worker.submit(
                save_reports, self.results, self.mode, self.lang, {kind: path},
                overwrite=True, branded=self.branded.get()
            )
        except (OSError, ValueError) as error:
            messagebox.showerror(self.text("export_error"), describe(error, self.lang), parent=self.root)
            return
        self.draw()
        self.root.after(40, self.finish_export, path)

    def finish_export(self, path: Path) -> None:
        if self.saving is None:
            return
        if not self.saving.done():
            self.root.after(40, self.finish_export, path)
            return
        future, self.saving = self.saving, None
        self.draw()
        try:
            future.result()
        except (OSError, ValueError) as error:
            messagebox.showerror(self.text("export_error"), describe(error, self.lang), parent=self.root)
        except Exception:
            # Third-party writers can raise format-specific exceptions.
            messagebox.showerror(self.text("export_error"), self.text("write_failed"), parent=self.root)
        else:
            messagebox.showinfo(self.text("saved"), str(path), parent=self.root)

    def draw(self) -> None:
        status = store.current()
        pro = is_pro(status)
        notice = store.expiration_notice(status, self.lang)
        self.plan_state = (status, notice)
        if not pro:
            self.branded.set(False)
            if self.mode not in STANDARD_MODES:
                self.mode = "standard"
                self.results = None
                self.files.clear()
                self.index = 0
        for widget in self.root.winfo_children():
            if not isinstance(widget, tk.Toplevel):
                widget.destroy()
        top = tk.Frame(self.root, bg=INK, padx=24, pady=16)
        top.pack(fill="x")
        label(top, "NEXVORA", 12, "#75E1CE", True).pack(side="left")
        label(top, "  /  ProfitRadar", 21, WHITE, True).pack(side="left")
        self.languages = ttk.Combobox(top, state="readonly", width=13,
                                      values=list(LANGUAGES.values()))
        self.languages.set(LANGUAGES[self.lang])
        self.languages.bind("<<ComboboxSelected>>", self.change_language)
        self.languages.pack(side="right")
        ttk.Button(top, text=self.text("help"), command=self.help_dialog).pack(side="right")
        ttk.Button(top, text=self.text("license"), command=self.license_dialog).pack(side="right", padx=8)
        if pro and self.results and not self.saving and not self.checking:
            ttk.Button(top, text=self.text("reconcile"), command=self.check_totals).pack(side="right")
        else:
            label(top, self.text("local"), 13, WHITE).pack(side="right", padx=16)

        panel = tk.Frame(self.root, bg=WHITE, width=315, padx=20, pady=22)
        panel.pack(side="left", fill="y")
        panel.pack_propagate(False)
        badge = "Pro" if pro else self.text("license_free")
        label(panel, notice or badge, 14, TEAL, True).pack(anchor="w", pady=(0, 6))
        label(panel, self.text("mode"), 16, bold=True).pack(anchor="w")
        self.modes = ttk.Combobox(panel, state="readonly", values=[self.text(k) if pro or k in STANDARD_MODES else "Pro · " + self.text(k) for k in FIELDS])
        self.modes.set(self.text(self.mode))
        self.modes.bind("<<ComboboxSelected>>", self.change_mode)
        self.modes.pack(fill="x", pady=(8, 12))
        if self.pending or self.saving or self.checking:
            self.modes.configure(state="disabled")
        state = "disabled" if self.pending or self.saving or self.checking else "normal"
        fields = FIELDS[self.mode]
        if self.mode in AD_MODES:
            fields += ("campaigns",)
        for field in fields:
            label(panel, self.text(field), bold=True).pack(anchor="w", pady=(10, 2))
            row = tk.Frame(panel, bg=WHITE)
            row.pack(fill="x")
            ttk.Button(row, text=self.text("choose"), state=state,
                       command=lambda key=field: self.choose(key)).pack(side="right")
            if field == "campaigns" and field in self.files:
                ttk.Button(row, text="×", width=2, command=self.clear_campaigns,
                           state=state).pack(side="right")
            filename = self.files[field].name if field in self.files else "—"
            if len(filename) > 19:
                filename = filename[:8] + "…" + filename[-10:]
            label(row, filename, 13, MUTED).pack(side="left")
        ttk.Separator(panel).pack(fill="x", pady=20)
        self.run_button = ttk.Button(panel, text=self.text("run"), command=self.run,
                                     state=state if all(k in self.files for k in FIELDS[self.mode]) else "disabled")
        self.run_button.pack(fill="x")
        self.demo_button = ttk.Button(panel, text=self.text("demo"), command=self.demo, state=state)
        self.demo_button.pack(fill="x", pady=8)
        body = tk.Frame(self.root, bg=PAPER, padx=24, pady=22)
        body.pack(expand=True, fill="both")
        title = tk.Frame(body, bg=PAPER)
        title.pack(fill="x", pady=(0, 16))
        label(title, self.text("results"), 23, bold=True).pack(side="left")
        if self.saving or self.checking:
            label(body, self.text("saving" if self.saving else "checking"), 16, TEAL).pack(anchor="w", pady=10)
            progress = ttk.Progressbar(body, mode="indeterminate")
            progress.pack(fill="x")
            progress.start()
        elif self.results:
            if not pro:
                ttk.Button(title, text="Pro · Excel / PDF", command=self.license_dialog).pack(side="left", padx=5)
            for kind, caption in ([("xlsx", "Excel"), ("pdf", "PDF")] if pro else []):
                ttk.Button(title, text=caption, width=6,
                           command=lambda fmt=kind: self.export_report(fmt)).pack(side="left", padx=4)
            self.show_results(body, title, self.results)
        else:
            message = self.text("busy" if self.pending else "ready")
            if self.error:
                message = describe(self.error, self.lang)
            self.show_text(body, message, "#AB3030" if self.error else MUTED)

    def change_language(self, event: tk.Event) -> None:
        self.language(tuple(LANGUAGES)[self.languages.current()])

    def change_mode(self, event: tk.Event) -> None:
        self.select_mode(tuple(FIELDS)[self.modes.current()])

    def change_currency(self, event: tk.Event) -> None:
        self.index = self.currencies.current()
        self.draw()

    def show_results(self, body: tk.Frame, title: tk.Frame, results: Results) -> None:
        if results.purchases:
            rows = [self.text("before"), ""]
            rows.extend(f"{p.name}    {money(p.product_cost, p.currency, self.lang)}"
                        for p in results.purchases)
            self.show_text(body, "\n".join(rows))
            return

        report = results.reports[self.index]
        self.currencies = ttk.Combobox(title, width=7, state="readonly",
                                      values=[r.currency for r in results.reports])
        self.currencies.current(self.index)
        self.currencies.bind("<<ComboboxSelected>>", self.change_currency)
        self.currencies.pack(side="right")
        label(title, f"{self.text('orders')}: {report.count}", 14, MUTED).pack(side="right", padx=12)
        grid = tk.Frame(body, bg=PAPER)
        grid.pack(fill="x", pady=(0, 12))
        grid.columnconfigure((0, 1), weight=1, uniform="metric")
        ads = results.advertising.get(report.currency)
        cards = ad_metrics(ads, report.currency, self.lang) if ads else metrics(report, self.lang)
        for i, (key, amount) in enumerate(cards.items()):
            tile = tk.Frame(grid, bg=WHITE, padx=14, pady=12)
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 6) if i % 2 == 0 else (6, 0),
                      pady=(0, 12))
            label(tile, self.text(key), 14, MUTED).pack(anchor="w")
            value = ads.total.before_ads if ads and key == "before_ads" else report.contribution
            accent = "#AB3030" if value < 0 else TEAL
            label(tile, amount, 20, accent if i >= 2 else INK, True,
                  wraplength=225, justify="left").pack(anchor="w")
        if ads:
            self.show_text(body, ad_details(ads, report.currency, self.lang))
        elif results.products:
            self.show_products(body, results.products[report.currency])
        else:
            self.show_text(body, details(report, self.lang))

    def show_products(self, body: tk.Frame, products: list[Product]) -> None:
        label(body, self.text("estimate"), 15, bold=True).pack(anchor="w", pady=(0, 6))
        frame = ttk.Frame(body)
        frame.pack(fill="both", expand=True)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        columns = ("sku", "units", "sales", "expenses", "contribution", "rate")
        table = ttk.Treeview(frame, columns=columns, show="headings", height=4)
        self.product_table = table
        for key, title, width in zip(columns, product_headers(self.lang),
                                     (116, 58, 120, 160, 112, 155), strict=True):
            table.heading(key, text=title)
            table.column(key, width=width, minwidth=width, anchor="w" if key == "sku" else "e")
        table.tag_configure("loss", foreground="#AB3030")
        for item in products:
            table.insert("", "end", values=product_values(item, self.lang),
                         tags=("loss",) if item.contribution < 0 else ())
        vertical = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

    def show_text(self, body: tk.Frame, value: str, color: str = INK) -> None:
        scroll = ttk.Scrollbar(body)
        self.output = tk.Text(body, wrap="word", bg=WHITE, fg=color, font=("Helvetica Neue", 15),
                              padx=18, pady=18, spacing3=6, borderwidth=0, highlightthickness=0,
                              yscrollcommand=scroll.set, width=1, height=1)
        scroll.configure(command=self.output.yview)
        scroll.pack(side="right", fill="y")
        self.output.pack(expand=True, fill="both")
        self.output.insert("1.0", value)
        self.output.configure(state="disabled")


def main() -> None:
    parser = argparse.ArgumentParser(description=f"ProfitRadar v{DISPLAY_VERSION}")
    parser.add_argument("--version", action="version", version=f"ProfitRadar {DISPLAY_VERSION}")
    parser.add_argument("--lang", choices=LANGUAGES, default="tr")
    args = parser.parse_args()
    root = tk.Tk()
    Dashboard(root, args.lang)
    root.mainloop()


if __name__ == "__main__":
    main()
