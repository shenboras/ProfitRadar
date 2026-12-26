"""A single window around the same report function that the command line uses."""
import tkinter as tk
from decimal import Decimal
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from supplierguard import messages
from supplierguard.calculation import DEFAULT_THRESHOLDS, ReportRow
from supplierguard.cli import ReportOutcome, create_report
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.form import FormError, FormValues, build_request, unlisted_path_for
from supplierguard.options import ReportRequest

_FILE_ROWS = (("store", None), ("previous", "previous_date"), ("current", "current_date"),
              ("mapping", None))
_COLUMN_WIDTHS = (150, 110, 95, 95, 95, 80, 210)
_CSV_TYPES = ((messages.CSV_FILES, "*.csv"), (messages.ALL_FILES, "*"))
_WARNING_COLORS = {"background": "#fde8c8", "foreground": "#3a2400"}


class Window:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(messages.WINDOW_TITLE)
        root.minsize(880, 560)
        self.variables: dict[str, tk.Variable] = {
            name: tk.StringVar(root) for name in
            ("store", "previous", "current", "mapping", "previous_date", "current_date")}
        self.variables["cost_up"] = tk.StringVar(root, str(DEFAULT_THRESHOLDS.cost_up_pct))
        self.variables["low_margin"] = tk.StringVar(root, str(DEFAULT_THRESHOLDS.low_margin_pct))
        self.variables["excel"] = tk.BooleanVar(root, True)
        self.variables["other_suppliers"] = tk.BooleanVar(root, False)
        self.status = tk.StringVar(root, messages.FORM_INTRO)

        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        self._add_files(frame)
        self._add_options(frame)
        self.create_button = ttk.Button(frame, text=messages.CREATE_BUTTON, command=self.create)
        self.create_button.pack(anchor="w", pady=(12, 8))
        self.status_label = ttk.Label(frame, textvariable=self.status, justify="left")
        self.status_label.pack(fill="x")
        self.status_label.bind(
            "<Configure>", lambda event: self.status_label.configure(wraplength=event.width))
        self.table = self._add_table(frame)

    def _add_files(self, parent: ttk.Frame) -> None:
        grid = ttk.Frame(parent)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        ttk.Label(grid, text=messages.DATE_COLUMN).grid(row=0, column=3, sticky="w", padx=(12, 0))
        for row, (name, date_name) in enumerate(_FILE_ROWS, start=1):
            ttk.Label(grid, text=messages.FORM_LABELS[name]).grid(row=row, column=0, sticky="w")
            ttk.Entry(grid, textvariable=self.variables[name]).grid(
                row=row, column=1, sticky="ew", padx=8, pady=3)
            ttk.Button(grid, text=messages.CHOOSE_BUTTON,
                       command=lambda name=name: self.choose_file(name)).grid(row=row, column=2)
            if date_name:
                ttk.Entry(grid, textvariable=self.variables[date_name], width=12).grid(
                    row=row, column=3, padx=(12, 0))

    def _add_options(self, parent: ttk.Frame) -> None:
        limits = ttk.Frame(parent)
        limits.pack(fill="x", pady=(12, 4))
        for name in ("cost_up", "low_margin"):
            ttk.Label(limits, text=messages.FORM_LABELS[name]).pack(side="left")
            ttk.Entry(limits, textvariable=self.variables[name], width=7).pack(
                side="left", padx=(6, 24))
        for name in ("excel", "other_suppliers"):
            ttk.Checkbutton(parent, text=messages.FORM_LABELS[name],
                            variable=self.variables[name]).pack(anchor="w")

    def _add_table(self, parent: ttk.Frame) -> ttk.Treeview:
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=(10, 0))
        columns = [str(index) for index in range(len(messages.TABLE_HEADINGS))]
        table = ttk.Treeview(frame, columns=columns, show="headings", height=8)
        for column, heading, width in zip(columns, messages.TABLE_HEADINGS, _COLUMN_WIDTHS):
            anchor = "w" if column in (columns[0], columns[-1]) else "e"
            table.heading(column, text=heading, anchor=anchor)
            table.column(column, width=width, anchor=anchor)
        table.tag_configure("warning", **_WARNING_COLORS)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        table.pack(side="left", fill="both", expand=True)
        return table

    def choose_file(self, name: str) -> None:
        chosen = filedialog.askopenfilename(parent=self.root, title=messages.FORM_LABELS[name],
                                            filetypes=_CSV_TYPES)
        if chosen:
            self.variables[name].set(chosen)

    def create(self) -> None:
        self.table.delete(*self.table.get_children())  # never leave results of an older run
        self.status.set("")
        try:
            request = self._ask_request()
            if request is not None:
                self._show(request, create_report(request))
        except FormError as error:
            self.status.set(str(error))
        except SupplierGuardError as error:
            self.status.set(messages.format_error(error))
        except Exception:  # last resort: details could expose customer data
            self.status.set(messages.format_error(SupplierGuardError(ErrorCode.INTERNAL_ERROR)))

    def _ask_request(self) -> ReportRequest | None:
        values = FormValues(**{name: variable.get() for name, variable in self.variables.items()})
        build_request(values, Path(messages.DEFAULT_REPORT_NAME))  # check before asking for a path
        chosen = filedialog.asksaveasfilename(
            parent=self.root, title=messages.SAVE_TITLE, defaultextension=".csv",
            initialfile=messages.DEFAULT_REPORT_NAME, filetypes=_CSV_TYPES)
        if not chosen:
            return None
        output = Path(chosen)
        unlisted = unlisted_path_for(output)
        # The save dialog has asked about the report itself, but not about the second file.
        if values.other_suppliers and unlisted.exists() and not messagebox.askyesno(
                messages.WINDOW_TITLE, messages.CONFIRM_OVERWRITE.format(name=unlisted.name),
                parent=self.root):
            return None
        return build_request(values, output)

    def _show(self, request: ReportRequest, outcome: ReportOutcome) -> None:
        for row in outcome.rows:
            self.table.insert("", "end", values=_table_values(row),
                              tags=() if row.status == "OK" else ("warning",))
        lines = [messages.FORM_SUCCESS.format(total=len(outcome.rows), warned=outcome.warned,
                                              path=request.output)]
        if outcome.period is None:
            lines.append(messages.FORM_PERIOD_UNKNOWN)
        if outcome.skipped_rows:
            lines.append(messages.SKIPPED.format(count=outcome.skipped_rows))
        if request.unlisted_output is not None:
            lines.append(messages.UNLISTED.format(count=outcome.unlisted_count,
                                                  path=request.unlisted_output))
        lines.append(messages.MARGIN_NOTE)
        self.status.set("\n".join(lines))


def _table_values(row: ReportRow) -> tuple[str, ...]:
    return (row.variant_id, f"{_number(row.effective_price)} {row.currency}",
            _number(row.previous_cost), _number(row.current_cost),
            f"%{_number(row.cost_change_pct)}", f"%{_number(row.margin_pct)}",
            messages.STATUS_LABELS[row.status])


def _number(value: Decimal) -> str:
    return format(value, ".2f").replace(".", ",")


def main() -> None:
    root = tk.Tk()
    Window(root)
    root.mainloop()


if __name__ == "__main__":
    main()
