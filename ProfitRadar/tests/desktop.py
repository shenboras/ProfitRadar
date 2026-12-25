"""Native checks. Run explicitly with python3 -m unittest tests.desktop."""

import gc
import tkinter as tk
import unittest
from .paid import active_license
from time import monotonic, sleep
from tkinter import ttk
from unittest.mock import patch

from profitradar.gui import Dashboard
from profitradar.reports import examples


class DesktopTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())
        gc.collect()  # Finalize old Tk interpreters on the main thread.
        self.root = tk.Tk()
        self.errors = []
        self.root.report_callback_exception = lambda *args: self.errors.append(args)
        self.app = Dashboard(self.root)
        self.root.update()

    def tearDown(self) -> None:
        self.app.close()
        del self.app, self.root
        gc.collect()
        self.assertFalse(self.errors)

    def wait_for_result(self) -> None:
        deadline = monotonic() + 5
        while (self.app.pending or self.app.saving or self.app.checking) and monotonic() < deadline:
            self.root.update()
            sleep(0.01)
        self.assertIsNone(self.app.pending)
        self.assertIsNone(self.app.saving)
        self.assertIsNone(self.app.checking)
        self.root.update()

    def select(self, widget: ttk.Combobox, index: int) -> None:
        widget.current(index)
        widget.event_generate("<<ComboboxSelected>>")
        self.root.update()

    def output(self) -> str:
        return self.app.output.get("1.0", "end")

    def test_language_and_currency(self) -> None:
        self.select(self.app.modes, 2)
        self.app.demo_button.invoke()
        self.wait_for_result()
        self.assertIn("-7,00 EUR", self.output())
        self.select(self.app.currencies, 1)
        result = self.app.results
        for index, text in [(1, "Break-even"), (2, "Нулев принос"), (0, "Başabaş")]:
            self.select(self.app.languages, index)
            self.assertIn(text, self.output())
            self.assertEqual(self.app.currencies.get(), "USD")
            self.assertIs(result, self.app.results)
            self.assertEqual(self.app.files, examples("full"))
            self.assertGreater(self.app.output.winfo_height(), 60)

    def test_file_selection(self) -> None:
        self.assertTrue(self.app.run_button.instate(["disabled"]))
        with patch("profitradar.gui.filedialog.askopenfilename",
                   return_value=str(examples("standard")["orders"])):
            self.app.choose("orders")
        self.app.run_button.invoke()
        self.wait_for_result()
        self.assertIn("A-1006", self.output())
        self.select(self.app.modes, 1)
        self.assertFalse(self.app.files)
        self.assertNotIn("A-1006", self.output())
        self.app.demo_button.invoke()
        self.wait_for_result()
        self.assertIn("#101    45,00 EUR", self.output())
        self.select(self.app.languages, 1)
        self.assertIn("#101    45.00 EUR", self.output())

    def test_error_translation(self) -> None:
        self.app.files = {"orders": examples("full")["orders"]}
        self.app.run()
        self.wait_for_result()
        self.assertIn("Satır 1", self.output())
        self.select(self.app.languages, 2)
        self.assertIn("Ред 1", self.output())
        self.assertIn("Очакван", self.output())

    def test_product_table(self) -> None:
        self.select(self.app.modes, 3)
        self.app.demo_button.invoke()
        self.wait_for_result()
        for index, header, value in [(0, "Adet", "15,40"), (1, "Units", "15.40"), (2, "Брой", "15,40")]:
            self.select(self.app.languages, index)
            table = self.app.product_table
            self.assertEqual(table.heading("units", "text"), header)
            first, second = table.get_children()
            self.assertEqual(table.set(first, "contribution"), value)
            self.assertEqual(table.set(second, "sku"), "BAG")
            self.assertTrue(table.bbox(first))
        self.select(self.app.currencies, 1)
        table = self.app.product_table
        row, = table.get_children()
        self.assertEqual(table.set(row, "contribution"), "10,00")

    def test_ads(self) -> None:
        self.root.geometry("920x610")
        self.select(self.app.modes, 4)
        self.app.demo_button.invoke()
        self.wait_for_result()
        self.assertIn("ROAS: 6,50×", self.output())
        self.select(self.app.languages, 1)
        self.assertIn("ROAS: 6.50×", self.output())
        self.assertIn("Unassigned", self.output())
        self.select(self.app.modes, 5)
        self.app.demo_button.invoke()
        self.wait_for_result()
        self.assertTrue(self.app.demo_button.winfo_ismapped())
        self.select(self.app.languages, 2)
        self.assertIn("Принос преди реклама", self.output())
        self.select(self.app.currencies, 1)
        self.assertIn("10,00 USD", self.output())
        self.app.clear_campaigns()
        self.app.run_button.invoke()
        self.wait_for_result()
        self.assertNotIn("ROAS:", self.output())

    def test_export(self) -> None:
        from importlib.util import find_spec
        from pathlib import Path
        from tempfile import TemporaryDirectory

        if not find_spec("reportlab") or not find_spec("openpyxl"):
            self.skipTest("export packages")
        self.select(self.app.modes, 3)
        self.app.demo_button.invoke()
        self.wait_for_result()
        self.select(self.app.languages, 2)
        with TemporaryDirectory() as directory, patch("profitradar.gui.messagebox") as messages:
            for kind in ("pdf", "xlsx"):
                path = Path(directory) / f"report.{kind}"
                with patch("profitradar.gui.filedialog.asksaveasfilename", return_value=str(path)):
                    self.app.export_report(kind)
                    self.wait_for_result()
                self.assertTrue(path.is_file())
            self.assertEqual(messages.showinfo.call_count, 2)
            messages.showerror.assert_not_called()

    def test_license_dialog(self) -> None:
        from profitradar.licensing import License, Status
        from datetime import date

        active = Status("license_active", License("Demo", date.min, date.max))
        for lang in ("tr", "en", "bg"):
            self.app.language(lang)
            with patch("profitradar.gui.store.current", return_value=active):
                self.app.license_dialog()
                self.root.update()
                dialog, = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]
                panel, = dialog.winfo_children()
                box, = [w for w in panel.winfo_children() if isinstance(w, ttk.Checkbutton)]
                self.assertEqual(box.cget("text"), self.app.text("license_brand"))
                box.invoke()
                self.assertTrue(self.app.branded.get())
                button = panel.winfo_children()[-1]
                with patch("profitradar.gui.messagebox.askyesno", return_value=True), \
                     patch("profitradar.gui.store.remove") as remove:
                    button.invoke()
                    remove.assert_called_once()
                self.assertFalse(self.app.branded.get())
                for child in self.root.winfo_children():
                    if isinstance(child, tk.Toplevel):
                        child.destroy()

    def test_background_export_failure(self) -> None:
        from threading import Event

        release = Event()
        self.app.demo_button.invoke()
        self.wait_for_result()
        result = self.app.results

        def fail(*args: object, **kwargs: object) -> None:
            release.wait(timeout=3)
            raise OSError("test")

        with patch("profitradar.gui.save_reports", side_effect=fail) as writer, \
             patch("profitradar.gui.filedialog.asksaveasfilename", return_value="report.pdf"), \
             patch("profitradar.gui.messagebox") as messages:
            self.app.export_report("pdf")
            self.assertIsNotNone(self.app.saving)
            self.app.export_report("pdf")
            self.select(self.app.languages, 1)
            self.assertTrue(self.app.run_button.instate(["disabled"]))
            release.set()
            self.wait_for_result()
            writer.assert_called_once()
            messages.showerror.assert_called_once()
            self.assertIs(result, self.app.results)
            self.assertIn("Break-even", self.output())

    def test_pilot(self) -> None:
        from profitradar.reports import EXAMPLES

        self.app.demo_button.invoke()
        self.wait_for_result()
        original = self.app.results
        for lang, filename, method in [("tr", "control_standard.csv", "showinfo"),
                                       ("en", "control_shopify.csv", "showwarning"),
                                       ("bg", "orders.csv", "showerror")]:
            self.app.language(lang)
            with patch("profitradar.gui.filedialog.askopenfilename", return_value=str(EXAMPLES / filename)), \
                 patch("profitradar.gui.messagebox") as messages:
                self.app.check_totals()
                self.wait_for_result()
                getattr(messages, method).assert_called_once()
                self.assertIs(original, self.app.results)

    def test_help(self) -> None:
        from profitradar import DISPLAY_VERSION

        self.root.geometry("920x610")
        for lang in ("tr", "en", "bg"):
            self.app.language(lang)
            self.app.help_dialog()
            self.root.update()
            dialog, = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]
            panel, = dialog.winfo_children()
            texts = [widget.cget("text") for widget in panel.winfo_children()]
            self.assertIn(DISPLAY_VERSION, texts[0])
            self.assertIn(self.app.text("scope_help"), texts)
            panel.winfo_children()[-1].invoke()

    def test_standard_limits_and_expiry(self) -> None:
        from profitradar.licensing import Status

        self.select(self.app.modes, 3)
        self.app.demo_button.invoke()
        self.wait_for_result()
        self.assertTrue(self.app.results.products)
        with patch("profitradar.license_store.current", return_value=Status("license_expired")), \
             patch.object(self.app, "license_dialog") as dialog:
            self.app.draw()
            self.assertEqual(self.app.mode, "standard")
            self.assertIsNone(self.app.results)
            self.app.select_mode("ads")
            dialog.assert_called_once()
            self.app.demo_button.invoke()
            self.wait_for_result()
            self.assertIn("A-1006", self.output())
            self.app.check_totals()
            self.app.export_report("pdf")
            self.assertEqual(dialog.call_count, 3)
