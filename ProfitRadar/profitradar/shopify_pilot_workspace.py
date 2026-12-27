"""One local entry point for setup, import, backup and isolated restore."""

import argparse
import os
from pathlib import Path
import sqlite3
import subprocess
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .live_revision_view import create_server
from .shopify_manual_cost import ShopifyManualCosts
from .shopify_order_csv import CSV_SCOPE, CSV_SHOP
from .shopify_order_sync import PILOT_SCOPE, ShopifyOrderSync
from .shopify_pilot_backup import PilotFiles, create_backup, restore_backup

SHOP = "nexvora-test.myshopify.com"


def prepare_pilot(files, *, scope=PILOT_SCOPE):
    files.database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not files.database.exists():
        ShopifyOrderSync(files.database).grant(*scope)
    ShopifyManualCosts(files.database).grant_cost_approval(*scope)


def open_pilot(files, timezone, *, restored=False, launch_browser=True, csv_pilot=False):
    scope, shop = (CSV_SCOPE, CSV_SHOP) if csv_pilot else (PILOT_SCOPE, SHOP)
    server, url = create_server(
        files.database, *scope, None, order_source=(files.database, shop),
        order_costs=files.costs, order_expenses=files.expenses, order_timezone=timezone,
        enable_order_costs=True, enable_alert_history=True, read_only_orders=restored, enable_order_csv=csv_pilot,
    )
    with server:
        if launch_browser:
            subprocess.run(["/usr/bin/open", url], check=True)
            message = "Geri yüklenen kopya açıldı." if restored else "ProfitRadar sipariş ekranı açıldı."
            print(f"{message} Kapatmak için Control+C.", flush=True)
        else:
            print(url, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def _open_csv(workspace, timezone, *, launch_browser=True):
    files = PilotFiles.in_directory(workspace / "ProfitRadar-Satici-CSV-Pilotu")
    prepare_pilot(files, scope=CSV_SCOPE)
    open_pilot(files, timezone, csv_pilot=True, launch_browser=launch_browser)


def _choose_backup(root):
    backups = sorted((path.parent for path in root.glob("pilot-*/manifest.json")), reverse=True)
    if not backups:
        print("Henüz pilot yedeği yok.")
        return None
    for position, path in enumerate(backups, 1):
        print(f"{position}. {path.name}")
    selection = input("Ayrı kopyada açılacak yedek (Enter ile menü): ").strip()
    if not selection:
        return None
    if not selection.isascii() or not selection.isdecimal() or not 1 <= int(selection) <= len(backups):
        raise ValueError("Geçerli bir yedek numarası seçin.")
    return backups[int(selection) - 1]


def _menu(workspace, files, timezone):
    backup_root = workspace / "ProfitRadar-Yedekleri"
    restore_root = workspace / "ProfitRadar-Geri-Yukleme"
    while True:
        print("\nProfitRadar yerel pilotu\n"
              "1. Sipariş ekranını aç\n"
              "2. Shopify test siparişlerini aktar\n"
              "3. Yedek oluştur\n"
              "4. Yedeği ayrı kopyada aç\n"
              "5. Satıcı CSV pilotunu aç\n"
              "0. Çıkış")
        choice = input("Seçim: ").strip()
        try:
            if choice in ("0", ""):
                return
            if choice == "1":
                open_pilot(files, timezone)
            elif choice == "2":
                subprocess.run([str(workspace / "Shopify-Siparis-Aktarimi.command")], check=True)
            elif choice == "3":
                print(f"Yedek hazır: {create_backup(files, backup_root, timezone=timezone)}")
            elif choice == "4":
                backup = _choose_backup(backup_root)
                if backup is not None:
                    restored, saved_timezone = restore_backup(backup, restore_root)
                    print(f"Geri yüklenen çalışma dizini: {restored.database.parent}")
                    open_pilot(restored, saved_timezone, restored=True)
            elif choice == "5":
                _open_csv(workspace, timezone)
            else:
                print("Menüden bir işlem seçin.")
        except (OSError, ValueError, sqlite3.Error, ZoneInfoNotFoundError, subprocess.SubprocessError) as error:
            print(f"İşlem tamamlanamadı. {error}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="ProfitRadar Shopify sipariş pilotu kurulumu ve yedek yönetimi.")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("action", choices=("menu", "open", "backup", "restore", "csv"), nargs="?", default="menu")
    parser.add_argument("--backup", type=Path)
    parser.add_argument("--print-url", action="store_true")
    args = parser.parse_args(argv)
    os.umask(0o077)
    workspace = args.workspace.resolve()
    timezone = os.environ.get("NEXVORA_ORDER_TIMEZONE", "Europe/Istanbul")
    try:
        if args.action == "restore":
            if args.backup is None:
                parser.error("Geri yükleme için --backup ile bir yedek dizini belirtin.")
            restored, saved_timezone = restore_backup(args.backup, workspace / "ProfitRadar-Geri-Yukleme")
            if not args.print_url:
                print(f"Geri yüklenen çalışma dizini: {restored.database.parent}")
            open_pilot(restored, saved_timezone, restored=True, launch_browser=not args.print_url)
            return
        ZoneInfo(timezone)
        if args.action == "csv":
            _open_csv(workspace, timezone, launch_browser=not args.print_url)
            return
        files = PilotFiles.in_workspace(workspace)
        prepare_pilot(files)
        if args.action == "menu":
            _menu(workspace, files, timezone)
        elif args.action == "open":
            open_pilot(files, timezone, launch_browser=not args.print_url)
        else:
            print(f"Yedek hazır: {create_backup(files, workspace / 'ProfitRadar-Yedekleri', timezone=timezone)}")
    except (KeyboardInterrupt, EOFError):
        pass
    except (OSError, ValueError, sqlite3.Error, ZoneInfoNotFoundError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
