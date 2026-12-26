"""Publisher-only Turkish desktop interface."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from license_manager import backups
import tkinter as tk
from datetime import UTC, date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable

from cryptography.exceptions import UnsupportedAlgorithm

from license_manager.service import Workspace, save
from profitradar.plans import LAUNCH_LIMIT, OFFERS
from tools.issuer import create_key

LABELS = {"trial": "Deneme", "pilot": "Pilot", "annual": "Yıllık",
          "launch": "Lansman", "renewal": "Yenileme"}
PLANS = {"Pro · Satış / Yenileme": "pro", "Deneme · 14 gün": "trial", "Pilot · 30 gün": "pilot"}


def destination(name: str) -> Path | None:
    suffix = Path(name).suffix
    value = filedialog.asksaveasfilename(initialfile=name, defaultextension=suffix,
                                        title="Yeni dosya seçin · Üzerine yazılmaz")
    if not value:
        return None
    path = Path(value)
    if path.suffix != suffix or path.exists() or path.is_symlink():
        raise ValueError(f"Kullanılmayan bir {suffix} dosya adı seçin.")
    return path


class Manager:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Nexvora License Manager 0.2.1")
        self.folder = Path.home() / "Nexvora Backups"
        self.lock()

    def clear(self) -> None:
        for widget in self.root.winfo_children():
            widget.destroy()
        self.body = ttk.Frame(self.root, padding=24)
        self.body.pack(fill="both", expand=True)

    def button(self, frame: ttk.Frame, label: str, action: Callable) -> None:
        def run() -> None:
            try:
                action()
            except (OSError, ValueError, OverflowError, sqlite3.Error, UnsupportedAlgorithm, TypeError) as error:
                messagebox.showerror("İşlem tamamlanamadı", str(error))
        ttk.Button(frame, text=label, command=run).pack(side="left", padx=3)

    def lock(self) -> None:
        self.backup_password = None
        self.rows = []
        self.codes = {}
        self.workspace = None
        self.clear()
        self.root.minsize(480, 240)
        self.root.geometry("650x280")
        ttk.Label(self.body, text="Nexvora License Manager", font=("Helvetica", 24, "bold")).pack(pady=16)
        ttk.Label(self.body, text="ProfitRadar   /   Yerel yayıncı paneli").pack()
        row = ttk.Frame(self.body)
        row.pack(pady=24)
        self.button(row, "Yedek geçmişi", self.history)
        self.button(row, "Anahtarı aç", lambda: self.open(False))
        self.button(row, "Yeni yayıncı oluştur", lambda: self.open(True))
        ttk.Label(self.body, text="Mevcut satışlar için orijinal anahtarı ve kayıt klasörünü kullanın.").pack()

    def open(self, new: bool) -> None:
        if new:
            path = destination("issuer.pem")
        else:
            selected = filedialog.askopenfilename(title="Şifreli yayıncı anahtarını seçin")
            path = Path(selected) if selected else None
        if not path:
            return
        ledger = path.resolve().with_suffix(".sales.sqlite3")
        if new and ledger.exists():
            raise ValueError("Bu adla satış kaydı var. Başka bir ad seçin.")
        initialize = not ledger.exists()
        if initialize and not new and not messagebox.askyesno(
                "Satış kaydı yok", "Eski satışlar varsa iptal edip yedeği geri yükleyin. "
                "Bu anahtar için ilk kez boş kayıt oluşturulsun mu?", default="no"):
            return
        password = simpledialog.askstring("Yayıncı", "Anahtar parolası · En az 12 bayt", show="•")
        if not password:
            return
        if new:
            if password != simpledialog.askstring("Yayıncı", "Parolayı tekrar girin", show="•"):
                raise ValueError("Parolalar eşleşmedi.")
            create_key(path, password.encode())
        try:
            workspace = Workspace(path, password.encode(), initialize=initialize)
        except (TypeError, UnsupportedAlgorithm, ValueError) as error:
            if isinstance(error, ValueError) and str(error).startswith("Kayıt"):
                raise
            raise ValueError("Anahtar, parola veya satış kaydı geçersiz.") from error
        self.backup_password = self.password(password)
        if self.backup_password is None:
            return
        self.dashboard(workspace)

    def dashboard(self, workspace: Workspace) -> None:
        self.workspace = workspace
        self.clear()
        self.root.minsize(1030, 520)
        self.root.geometry("1060x640")
        header = ttk.Frame(self.body)
        header.pack(fill="x")
        ttk.Label(header, text="ProfitRadar", font=("Helvetica", 23, "bold")).pack(side="left", padx=8)
        self.button(header, "Müşteri ekle", self.register)
        self.button(header, "Açık anahtar", self.public)
        self.button(header, "Şimdi yedekle", self.backup)
        self.button(header, "Yedek geçmişi", self.history)
        self.button(header, "Yenile", self.refresh)
        self.button(header, "Kilitle", self.lock)
        ttk.Label(self.body, text=str(workspace.path)).pack(anchor="w", pady=8)
        self.state = ttk.Label(self.body, text="Otomatik yedek açık · Bu oturumda henüz yedek alınmadı.")
        self.state.pack(anchor="w")
        self.summary = ttk.Label(self.body, font=("Helvetica", 16, "bold"))
        self.summary.pack(anchor="w", pady=12)
        form = ttk.Frame(self.body)
        form.pack(fill="x")
        self.customer = ttk.Combobox(form, state="readonly", width=28)
        self.plan = ttk.Combobox(form, state="readonly", values=list(PLANS), width=21)
        self.plan.current(0)
        self.reference = ttk.Entry(form, width=17)
        self.start = ttk.Entry(form, width=13)
        self.start.insert(0, datetime.now(UTC).date().isoformat())
        for i, (label, field) in enumerate(zip(
                ("Müşteri", "Paket", "İşlem kodu", "Başlangıç · UTC"),
                (self.customer, self.plan, self.reference, self.start))):
            ttk.Label(form, text=label).grid(row=0, column=i, sticky="w")
            field.grid(row=1, column=i, padx=(0, 6))
        actions = ttk.Frame(form)
        actions.grid(row=1, column=4)
        self.button(actions, "Teklifi incele", self.issue)
        filters = ttk.Frame(self.body)
        filters.pack(fill="x", pady=(24, 8))
        ttk.Label(filters, text="Geçmişte ara  ").pack(side="left")
        self.search = ttk.Entry(filters)
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda event: self.filter())
        self.button(filters, "Seçili lisansı kaydet", self.recover)
        self.button(filters, "Seçili müşteriyle devam et", self.select)
        table = ttk.Frame(self.body)
        table.pack(fill="both", expand=True)
        columns = ("İşlem", "Müşteri", "Ad", "Tür", "Başlangıç", "Son gün", "EUR")
        self.tree = ttk.Treeview(table, show="headings", columns=columns, selectmode="browse")
        for column, width in zip(columns, (135, 110, 172, 95, 108, 108, 60)):
            self.tree.heading(column, text=column)
            self.tree.column(column, width=width)
        scroll = ttk.Scrollbar(table, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        previous = self.customer.get()
        self.codes = {f"{code} · {name}": code for code, name in self.workspace.customers().items()}
        self.customer.configure(values=list(self.codes))
        self.customer.set(previous if previous in self.codes else "")
        self.rows = self.workspace.history()
        total = sum(row["amount"] for row in self.rows)
        used = sum(row["offer"] == "launch" for row in self.rows)
        self.summary.configure(text=f"{len(self.codes)} müşteri     ·     {len(self.rows)} işlem"
                               f"     ·     {total} EUR kayıtlı satış     ·     Lansman {used}/{LAUNCH_LIMIT}")
        self.filter()

    def filter(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for row in self.rows:
            values = (*tuple(row)[:3], LABELS[row["offer"]], *tuple(row)[4:])
            if self.search.get().casefold() in " ".join(map(str, values)).casefold():
                self.tree.insert("", "end", iid=row["reference"], values=values)

    def register(self) -> None:
        code = simpledialog.askstring("Yeni müşteri", "Kalıcı müşteri kodu")
        if not code:
            return
        name = simpledialog.askstring("Yeni müşteri", "Lisansta görünecek ad")
        if name:
            self.workspace.register(code.strip(), name.strip())
            self.backup()
            self.refresh()
            self.customer.set(f"{code.strip()} · {name.strip()}")

    def issue(self) -> None:
        code = self.codes.get(self.customer.get())
        reference = self.reference.get().strip()
        if not code or not reference:
            raise ValueError("Müşteri ve tekil işlem kodu gerekli.")
        plan = PLANS[self.plan.get()]
        try:
            day = date.fromisoformat(self.start.get())
        except ValueError:
            raise ValueError("Başlangıç tarihini YYYY-AA-GG biçiminde yazın.") from None
        license = self.workspace.preview(code, plan, day)
        amount = OFFERS[license.offer]
        prompt = (f"{code} · {license.owner}\n{reference} · {LABELS[license.offer]} · {amount} EUR\n"
                  f"{day} — {license.end}\n\n")
        if amount:
            prompt += "Ödemeyi doğruladınız mı? "
        if not messagebox.askyesno("Lisans onayı", prompt + "İmzalanıp kaydedilsin mi?", default="no"):
            return
        path = destination("ProfitRadar.prlic")
        if path:
            data = self.workspace.issue(code, reference, plan, license, amount)
            self.backup()
            self.reference.delete(0, "end")
            self.search.delete(0, "end")
            self.refresh()
            try:
                save(path, data)
            except OSError as error:
                raise ValueError("İşlem kaydedildi. Tekrar satış yapmadan geçmişten kaydedin.") from error
            messagebox.showinfo("Lisans hazır", str(path))

    def selected(self) -> str:
        if not self.tree.selection():
            raise ValueError("Geçmişten bir işlem seçin.")
        return self.tree.selection()[0]

    def select(self) -> None:
        reference = self.selected()
        code = next(row["customer"] for row in self.rows if row["reference"] == reference)
        self.customer.current(list(self.codes.values()).index(code))
        self.plan.current(0)
        self.reference.delete(0, "end")

    def recover(self) -> None:
        data = self.workspace.recover(self.selected())
        path = destination("ProfitRadar.prlic")
        if path:
            save(path, data)

    def public(self) -> None:
        path = destination("issuer.pub")
        if path:
            save(path, self.workspace.public)

    def password(self, issuer_password: str) -> bytes | None:
        while True:
            value = simpledialog.askstring("Otomatik yedekleme",
                "Yedek parolası · En az 16 karakter\nBu oturumdaki yeni yedekler için kullanılır.", show="•")
            if value is None:
                return None
            if value != issuer_password and len(value.strip()) >= 16 and len(value.encode()) <= 120:
                again = simpledialog.askstring("Otomatik yedekleme", "Yedek parolasını doğrulayın", show="•")
                if again is None:
                    return None
                if again == value:
                    return value.encode()
            messagebox.showerror("Geçersiz parola",
                "Anahtar parolasından farklı, eşleşen bir parola girin. En fazla 120 bayt.")

    def run_task(self, title: str, action: Callable) -> object:
        dialog = tk.Toplevel(self.root)
        dialog.title("Nexvora")
        dialog.transient(self.root)
        dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        ttk.Label(dialog, text=title, padding=24).pack()
        bar = ttk.Progressbar(dialog, mode="indeterminate", length=300)
        bar.pack(pady=12)
        bar.start()
        dialog.grab_set()
        done = tk.BooleanVar()
        close = self.root.protocol("WM_DELETE_WINDOW")
        self.root.protocol("WM_DELETE_WINDOW", lambda: None)
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(action)

                def poll() -> None:
                    if future.done():
                        done.set(True)
                    else:
                        dialog.after(100, poll)

                dialog.after(50, poll)
                dialog.wait_variable(done)
                return future.result()
        finally:
            self.root.protocol("WM_DELETE_WINDOW", close)
            dialog.destroy()

    def backup(self) -> None:
        try:
            path = self.run_task("Yedek şifreleniyor ve doğrulanıyor…",
                lambda: backups.create(self.workspace, self.backup_password, self.folder))
        except Exception as error:
            self.state.configure(text="Yedek alınamadı · Şimdi yedekle ile yeniden deneyin.")
            messagebox.showwarning("Yedek alınamadı",
                f"Mevcut kayıtlar korunuyor. Satışı tekrarlamayın. Şimdi yedekle ile tekrar deneyin.\n{error}")
            return
        self.state.configure(text=f"Son doğrulanan yedek · {path.name}")

    def history(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Yedek geçmişi · UTC")
        window.transient(self.root)
        frame = ttk.Frame(window, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=str(self.folder)).pack(anchor="w")
        files = backups.history(self.folder)
        table = ttk.Treeview(frame, columns=("name", "size"), show="headings", height=10)
        table.heading("name", text="En yeni önce · ProfitRadar-YYYYMMDD-HHMMSSZ")
        table.column("name", width=440)
        table.heading("size", text="KiB")
        table.column("size", width=90)
        scroll = ttk.Scrollbar(frame, command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(fill="both", expand=True, pady=12)
        for index, path in enumerate(files):
            table.insert("", "end", iid=str(index), values=(path.name, path.stat().st_size // 1024))
        if not files:
            ttk.Label(frame, text="Henüz yedek yok.").pack()
        actions = ttk.Frame(frame)
        actions.pack()

        def selected(restore: bool) -> None:
            if not table.selection():
                raise ValueError("Önce bir yedek seçin.")
            path = files[int(table.selection()[0])]
            window.destroy()
            if restore:
                self.restore(path)
            else:
                self.run_task("Dosya bütünlüğü kontrol ediliyor…", lambda: backups.check_hash(path))
                messagebox.showinfo("SHA-256", "Dosya sağlama toplamı eşleşti. İçerik geri yüklemede doğrulanır.")

        self.button(actions, "SHA-256 kontrolü", lambda: selected(False))
        self.button(actions, "Ayrı klasöre geri yükle", lambda: selected(True))
        self.button(actions, "Kapat", window.destroy)
        window.grab_set()

    def restore(self, image: Path) -> None:
        password = simpledialog.askstring("Geri yükle", "Seçili yedeğin parolası", show="•")
        if not password:
            return
        key = simpledialog.askstring("Geri yükle", "Yayıncı anahtarının parolası", show="•")
        if not key:
            return
        parent = filedialog.askdirectory(title="Yeni kurtarma klasörünün oluşturulacağı konum")
        if not parent or not messagebox.askyesno("Geri yükleme onayı",
                f"{image.name}\n{parent}\nYeni klasörde satış kayıtları şifresiz saklanır. "
                "Aktif kayıtlar değişmez. Devam edilsin mi?", default="no"):
            return
        expected = self.workspace.public if self.workspace else None
        path = self.run_task("Yayıncı ve satış kayıtları doğrulanıyor…",
            lambda: backups.restore(image, password.encode(), key.encode(), Path(parent), expected))
        messagebox.showinfo("Geri yükleme tamamlandı",
            f"{path}\nKayıtları kontrol edin. İki kopyayı aynı anda satış için kullanmayın.")


if __name__ == "__main__":
    window = tk.Tk()
    Manager(window)
    window.mainloop()
