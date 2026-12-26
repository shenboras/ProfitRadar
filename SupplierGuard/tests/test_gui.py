"""The window itself, driven with a real but hidden Tk root."""
import tempfile
import tkinter
import unittest
from pathlib import Path
from unittest import mock

from supplierguard import messages
from supplierguard.cli import main as run_command
from supplierguard.gui import Window

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "shopify"


class Gui(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tkinter.Tk()
        except tkinter.TclError as error:
            self.skipTest(f"no display: {type(error).__name__}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output = Path(folder.name) / "rapor.csv"
        self.window = Window(self.root)
        self.fill(store="store_export.csv", previous="supplier_previous_excel.csv",
                  current="supplier_current_excel.csv", mapping="mapping_excel.csv")
        self.window.variables["previous_date"].set("01.11.2026")
        self.window.variables["current_date"].set("01.12.2026")

    def fill(self, **files: str) -> None:
        for name, file in files.items():
            self.window.variables[name].set(str(EXAMPLES / file))

    def press(self, answer: str | None = None, overwrite: bool = True) -> mock.Mock:
        chosen = str(self.output) if answer is None else answer
        with mock.patch("supplierguard.gui.filedialog.asksaveasfilename", return_value=chosen), \
                mock.patch("supplierguard.gui.messagebox.askyesno",
                           return_value=overwrite) as question:
            self.window.create_button.invoke()
        return question

    def table(self) -> list[tuple[str, ...]]:
        tree = self.window.table
        return [tuple(str(value) for value in tree.item(item, "values"))
                for item in tree.get_children()]

    def test_report_matches_the_command_line(self) -> None:
        self.press()
        expected = self.output.with_name("cli.csv")
        with mock.patch("sys.stdout"):
            code = run_command([
                "--store", str(EXAMPLES / "store_export.csv"),
                "--previous", str(EXAMPLES / "supplier_previous_excel.csv"),
                "--current", str(EXAMPLES / "supplier_current_excel.csv"),
                "--mapping", str(EXAMPLES / "mapping_excel.csv"), "--previous-date", "2026-11-01",
                "--current-date", "2026-12-01", "--output-format", "excel-tr",
                "--output", str(expected)])
        self.assertEqual(code, 0)
        self.assertEqual(self.output.read_bytes(), expected.read_bytes())

    def test_table_and_summary(self) -> None:
        self.press()
        rows = self.table()
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0], ("0042", "59,50 TRY", "50,00", "49,00", "%-2,00", "%17,65",
                                   messages.STATUS_LABELS["LOW_MARGIN"]))
        self.assertEqual(rows[1][-1], messages.STATUS_LABELS["COST_UP|LOW_MARGIN"])
        summary = self.window.status.get()
        for part in ("6 varyant", "5 varyantta", str(self.output), "ürün brüt marjı"):
            self.assertIn(part, summary)

    def test_error_clears_old_results_and_keeps_the_report(self) -> None:
        self.press()
        before = self.output.read_bytes()
        self.fill(mapping="mapping.csv")
        self.press()
        self.assertEqual(self.table(), [])
        self.assertIn("COLUMN_NOT_FOUND", self.window.status.get())
        self.assertEqual(self.output.read_bytes(), before)

    def test_form_error_is_shown_before_asking_where_to_save(self) -> None:
        self.window.variables["store"].set("")
        with mock.patch("supplierguard.gui.filedialog.asksaveasfilename") as dialog:
            self.window.create_button.invoke()
        dialog.assert_not_called()
        self.assertIn(messages.FORM_LABELS["store"], self.window.status.get())

    def test_cancelled_save_does_nothing(self) -> None:
        self.press(answer="")
        self.assertEqual((self.table(), self.output.exists()), ([], False))

    def test_other_suppliers_list_is_never_overwritten_silently(self) -> None:
        self.fill(store="store_export_multi_supplier.csv")
        self.window.variables["other_suppliers"].set(True)
        unlisted = self.output.with_name("rapor-disarida-kalanlar.csv")
        self.press().assert_not_called()
        self.assertTrue(unlisted.exists())
        self.assertIn("2", self.window.status.get())
        unlisted.write_bytes(b"mine")
        self.press(overwrite=False).assert_called_once()
        self.assertEqual(unlisted.read_bytes(), b"mine")
        self.press(overwrite=True)
        self.assertNotEqual(unlisted.read_bytes(), b"mine")

    def test_unexpected_failure_shows_no_details(self) -> None:
        with mock.patch("supplierguard.gui.create_report", side_effect=RuntimeError("SECRET")):
            self.press()
        self.assertIn("INTERNAL_ERROR", self.window.status.get())
        self.assertNotIn("SECRET", self.window.status.get())

    def test_choosing_a_file(self) -> None:
        for answer, expected in (("/x/yeni.csv", "/x/yeni.csv"), ("", "/x/yeni.csv")):
            with mock.patch("supplierguard.gui.filedialog.askopenfilename", return_value=answer):
                self.window.choose_file("store")
            self.assertEqual(self.window.variables["store"].get(), expected)


if __name__ == "__main__":
    unittest.main()
