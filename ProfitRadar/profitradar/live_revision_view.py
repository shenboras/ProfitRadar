"""Loopback-only viewer for one operator-authorized finance series."""
import argparse
import json
import os
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .bulk_editor import BulkEditor
from .shopify_price_batch import ShopifyPriceBatch
from .shopify_prices import ShopifyPrices
from .shopify_order_csv import CSV_SHOP, CSV_UPLOAD_LIMIT, ShopifyCsvOrders
from .shopify_order_sync import ShopifyOrderSync, read_order_snapshots
from .shopify_order_view import render_alert_activity, render_order_comparison, render_order_table, render_orders
from .contracts import ContractError, day, required
from .finance_revisions import FinanceRevisions
from .i18n import InputError
from .shopify_order_contribution import business_day, catalog_index, expense_catalog, order_contributions
from .shopify_manual_cost import ShopifyManualCosts
from .shopify_sku_alerts import DEFAULT_THRESHOLD, compare_skus, threshold_in_kurus
from .shopify_sku_alert_history import ShopifySkuAlertHistory
from .supplier_import import MAX_UPLOAD, MappingIssues, import_report
from .margin_simulator import simulate
from .price_spy import compare_prices
from .revision_view import _browser_data, load_history, render


def _date_range(filters, start_key, end_key):
    start = day(filters[start_key][0], start_key) if start_key in filters else None
    end = day(filters[end_key][0], end_key) if end_key in filters else None
    if start is not None and end is not None and start > end:
        raise ContractError("invalid range")
    return start, end


def _in_range(created, bounds):
    start, end = bounds
    return (start is None or start <= created) and (end is None or created <= end)


def create_server(database, actor, tenant, store, series, port=0, *, enable_approvals=False,
                  enable_bulk_editor=False, shopify=None, order_source=None, order_costs=None,
                  order_expenses=None, order_timezone="UTC", enable_order_costs=False, enable_alert_history=False,
                  read_only_orders=False, enable_order_csv=False):
    database = Path(database).resolve()
    scope = actor, tenant, store, series
    order_zone = ZoneInfo(order_timezone) if order_source is not None else None
    # Reject unavailable scopes before listening.
    orders_only = series is None
    if orders_only:
        if order_source is None or enable_approvals or enable_bulk_editor or shopify is not None:
            raise ValueError("Sipariş ekranı için yerel sipariş kaynağı gerekli.")
        order_database, order_shop = order_source
        read_order_snapshots(order_database, actor, tenant, store, order_shop)
    elif not load_history(database, *scope):
        raise LookupError("finance_series_unavailable")
    if enable_order_costs and order_source is None:
        raise ValueError("Maliyet girişi için Shopify sipariş kaynağı gerekli.")
    manual_costs = ShopifyManualCosts(order_source[0]) if enable_order_costs else None
    if enable_alert_history and order_source is None:
        raise ValueError("SKU uyarı geçmişi için Shopify sipariş kaynağı gerekli.")
    alert_history = ShopifySkuAlertHistory(order_source[0]) if enable_alert_history else None
    if enable_order_csv and (order_source is None or order_source[1] != CSV_SHOP or read_only_orders):
        raise ValueError("Shopify CSV aktarımı için ayrı satıcı pilotu gerekli.")
    order_importer = ShopifyOrderSync(order_source[0]) if enable_order_csv else None

    def order_versions():
        history = load_history(database, *scope) if not orders_only else []
        return history[-1]["batch"]["cost_versions"] if history else ()

    service = FinanceRevisions(database) if enable_approvals else None
    if shopify is not None and not enable_bulk_editor:
        raise ValueError("Shopify için BulkEditor etkin olmalı.")
    editor = (ShopifyPriceBatch(database, shopify) if shopify is not None else BulkEditor(database)) if enable_bulk_editor else None
    token = token_urlsafe(32)
    page_path = f"/{token}/"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # The local capability URL must stay out of request logs.
            pass

        def respond(self, status, content, kind="text/plain"):
            body = content.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def allowed_host(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_POST(self):
            request = urlsplit(self.path)
            import_orders = order_importer is not None and self.path == page_path + "orders-import"
            record_alerts = not read_only_orders and alert_history is not None and request.path == page_path + "orders-table"
            mark_alert = not read_only_orders and alert_history is not None and self.path == page_path + "alert-status"
            add_order_cost = not read_only_orders and manual_costs is not None and self.path == page_path + "order-cost"
            add_order_expenses = not read_only_orders and manual_costs is not None and self.path == page_path + "order-expenses"
            simulation = not orders_only and self.path == page_path + "simulate"
            writable = service is not None and self.path in (page_path + "approve", page_path + "import", page_path + "mapping")
            pricing = editor is not None and self.path in (page_path + "price-preview", page_path + "price-apply")
            restore = shopify is not None and self.path == page_path + "price-restore"
            bulk = shopify is not None and self.path in tuple(
                page_path + action for action in ("price-batch-preview", "price-batch-apply", "price-batch-resume")
            )
            if not self.allowed_host() or not (record_alerts or mark_alert or add_order_cost or add_order_expenses or simulation
                                               or writable or pricing or restore or bulk or import_orders):
                return self.respond(404, "Sayfa bulunamadı.")
            origin = f"http://127.0.0.1:{self.server.server_port}"
            if self.headers.get("Origin") != origin:
                return self.respond(403, "İstek bu ekrandan gelmelidir.")
            if record_alerts:
                if self.headers.get("Content-Length", "0") != "0" or self.headers.get("Transfer-Encoding"):
                    return self.respond(400, "Uyarı kontrolü yalnız dönem parametrelerini kabul eder.")
                return self.order_view(request, record_alerts=True)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if import_orders:
                    if not 0 < length <= CSV_UPLOAD_LIMIT or self.headers.get_content_type() != "text/csv":
                        return self.respond(400, "En fazla 2 MiB boyutunda bir Shopify CSV dosyası seçin.")
                    stats = order_importer.sync(actor, tenant, store, ShopifyCsvOrders(self.rfile.read(length)))
                    return self.respond(200, json.dumps(stats), "application/json")
                if self.path == page_path + "import":
                    if not 0 < length <= MAX_UPLOAD or self.headers.get_content_type() != "text/csv":
                        raise ValueError
                    result = import_report(service, actor, tenant, store, self.rfile.read(length),
                                           self.headers.get("X-Observed-On"))
                    return self.respond(200, json.dumps(result), "application/json")
                if not 0 < length <= 8192 or self.headers.get_content_type() != "application/json":
                    raise ValueError
                payload = json.loads(self.rfile.read(length))
                if mark_alert:
                    entry = required(payload, "key action", "alert_status")
                    alert_history.mark(actor, tenant, store, order_source[1], key=entry["key"], action=entry["action"])
                    return self.respond(200, '{"saved":true}', "application/json")
                if add_order_expenses:
                    entry = required(payload, "order_gid", "order_expenses")
                    created = manual_costs.record_expenses(
                        actor, tenant, store, order_source[1], order_gid=entry["order_gid"], amounts=entry,
                        imported=expense_catalog(order_expenses),
                    )
                    return self.respond(200, json.dumps({"created": created}), "application/json")
                if add_order_cost:
                    entry = required(payload, "order_gid line_gid valid_from unit_cost", "order_cost")
                    created = manual_costs.record(
                        actor, tenant, store, order_source[1], order_gid=entry["order_gid"], line_gid=entry["line_gid"],
                        valid_from=entry["valid_from"], unit_cost=entry["unit_cost"],
                        base=catalog_index(order_costs, order_versions()), timezone=order_timezone,
                    )
                    return self.respond(200, json.dumps({"created": created}), "application/json")
                if simulation:
                    scenario = required(payload, "revision", "scenario")
                    if type(scenario["revision"]) is not int:
                        raise ValueError
                    history = load_history(database, *scope)
                    snapshot = next((item for item in history if item["revision"] == scenario["revision"]), None)
                    if snapshot is None:
                        raise LookupError
                    result = simulate(snapshot, scenario)
                    result["competitor_prices"] = compare_prices(database, actor, tenant, store, result,
                                                                  scenario["effective_on"])
                    return self.respond(200, json.dumps(result), "application/json")
                if bulk:
                    if self.path.endswith("/price-batch-preview"):
                        intent = required(payload, "scenarios", "batch")
                        result = editor.propose_batch(*scope, intent["scenarios"])
                    elif self.path.endswith("/price-batch-resume"):
                        intent = required(payload, "batch_id", "batch")
                        result = editor.preview_remaining(*scope, intent["batch_id"])
                    else:
                        intent = required(payload, "batch_id confirmed", "batch")
                        result = editor.apply_batch(*scope, intent["batch_id"], confirmed=intent["confirmed"])
                    return self.respond(200, json.dumps(result), "application/json")
                if restore:
                    intent = required(payload, "original_id", "restore")
                    result = editor.propose_restore(*scope, intent["original_id"])
                    return self.respond(200, json.dumps(result), "application/json")
                if pricing:
                    if self.path.endswith("/price-preview"):
                        result = editor.propose_price(*scope, payload)
                    else:
                        intent = required(payload, "proposal_id confirmed proposed_price", "approval")
                        result = editor.apply_price(*scope, intent["proposal_id"],
                                                    confirmed=intent["confirmed"],
                                                    proposed_price=intent["proposed_price"])
                    return self.respond(200, json.dumps(result), "application/json")
                if self.path.endswith("/mapping"):
                    mapping = required(payload, "supplier_id supplier_sku candidates variant_id", "mapping")
                    service.replace_sku_mapping(
                        actor, tenant, store, mapping["supplier_id"], mapping["supplier_sku"],
                        expected=mapping["candidates"], variant=mapping["variant_id"],
                    )
                    return self.respond(200, '{"saved":true}', "application/json")
                payload = required(payload, "event_id variant_id new_cost valid_from", "approval")
                if not isinstance(payload["event_id"], str):
                    raise ValueError
                result = service.approve_and_apply(
                    *scope, payload["event_id"], variant_id=payload["variant_id"],
                    new_cost=payload["new_cost"], valid_from=payload["valid_from"],
                )
            except PermissionError:
                return self.respond(403, "Bu işlem için mağaza yetkiniz yok.")
            except LookupError:
                message = "SKU uyarısı bulunamadı." if mark_alert else "Teklif veya rapor zinciri bulunamadı."
                return self.respond(404, message)
            except MappingIssues as error:
                return self.respond(409, json.dumps(dict(issues=error.issues)), "application/json")
            except InputError:
                return self.respond(409, "Birim maliyeti veya maliyet kataloğu geçersiz.")
            except ContractError as error:
                if import_orders:
                    return self.respond(409, str(error))
                if mark_alert or add_order_cost or add_order_expenses or simulation or pricing or restore or bulk:
                    return self.respond(409, str(error))
                if self.path.endswith("/mapping"):
                    message = ("Eşleme değişmiş. Listeyi yenileyip tekrar deneyin."
                               if str(error) == "stale_mapping" else "Eşleme bilgileri geçersiz.")
                    return self.respond(409, message)
                if self.path.endswith("/import"):
                    return self.respond(409, f"CSV içe aktarılamadı · {error}")
                return self.respond(409, "Teklif veya katalog doğrulanamadı. Tarihi ve fiyatı kontrol edin.")
            except (ValueError, RecursionError):
                return self.respond(400, "İstek veya dosya geçersiz.")
            except sqlite3.Error:
                return self.respond(503, "İşlem şu anda kaydedilemiyor.")
            return self.respond(200, json.dumps({"revision": result["revision"]}), "application/json")

        def order_view(self, request, *, record_alerts=False):
            order_database, order_shop = order_source
            try:
                filters = parse_qs(request.query, keep_blank_values=True, max_num_fields=5)
            except ValueError:
                return self.respond(400, "Tarih aralığını kontrol edin.")
            if filters.keys() - {"start", "end", "compare_start", "compare_end", "alert_threshold"}:
                return self.respond(404, "Sayfa bulunamadı.")
            try:
                if any(len(values) != 1 for values in filters.values()):
                    raise ContractError("duplicate date")
                first = _date_range(filters, "start", "end")
                second = _date_range(filters, "compare_start", "compare_end")
                compare = any(second)
                if (compare or record_alerts) and not all((*first, *second)):
                    return self.respond(400, "Karşılaştırma için iki dönemin başlangıç ve bitiş tarihlerini girin.")
            except ContractError:
                return self.respond(400, "Tarih aralığını kontrol edin.")
            alert_threshold = filters.get("alert_threshold", [DEFAULT_THRESHOLD])[0]
            try:
                threshold = threshold_in_kurus(alert_threshold)
            except (InputError, ValueError):
                return self.respond(400, "Uyarı eşiği sıfırdan büyük, geçerli bir TL tutarı olmalı.")
            try:
                orders = read_order_snapshots(order_database, actor, tenant, store, order_shop)
                dated = [(order, business_day(order, order_zone)) for order in orders]
                selected = [(order, created) for order, created in dated
                            if _in_range(created, first) or (compare and _in_range(created, second))]
                orders = [order for order, _ in selected]
                manual = manual_costs.versions(actor, tenant, store, order_shop) if manual_costs else None
                expenses = manual_costs.expenses(actor, tenant, store, order_shop) if manual_costs else None
                contributions = order_contributions(orders, costs_path=order_costs, expenses_path=order_expenses,
                                                    cost_versions=order_versions(), timezone=order_timezone,
                                                    manual_costs=manual, manual_expenses=expenses)
                editable = not read_only_orders and manual_costs is not None and manual_costs.can_record(actor, tenant, store)
            except PermissionError:
                return self.respond(403, "Siparişleri görme yetkiniz yok.")
            except sqlite3.Error:
                return self.respond(503, "Shopify sipariş kayıtları şu anda okunamıyor.")
            except (ContractError, InputError, OSError):
                return self.respond(409, "Maliyet veya gider verisi okunamadı. Dosyaları kontrol edin.")
            items = [(order, created, contribution)
                     for (order, created), contribution in zip(selected, contributions, strict=True)]
            first_orders = [(order, contribution) for order, created, contribution in items
                            if _in_range(created, first)]
            table = render_order_table([order for order, _ in first_orders],
                                       [contribution for _, contribution in first_orders],
                                       editable=editable, filtered=bool(filters))
            if compare:
                second_orders = [(order, contribution) for order, created, contribution in items
                                 if _in_range(created, second)]
                sku_comparison = compare_skus(first_orders, second_orders, threshold)
                if record_alerts:
                    try:
                        alert_history.record(actor, tenant, store, order_shop, first=first, second=second,
                                             timezone=order_timezone, threshold=threshold, alerts=sku_comparison.alerts)
                    except PermissionError:
                        return self.respond(403, "Uyarıları kaydetme yetkiniz yok.")
                    except sqlite3.Error:
                        return self.respond(503, "SKU uyarıları şu anda kaydedilemiyor.")
            resolved_skus = set()
            if alert_history is not None:
                try:
                    active, history, resolved_skus = alert_history.activity(
                        actor, tenant, store, order_shop, periods=(*first, *second) if compare else None,
                    )
                    table += render_alert_activity(active, history)
                except PermissionError:
                    return self.respond(403, "Uyarı geçmişini görme yetkiniz yok.")
                except sqlite3.Error:
                    return self.respond(503, "SKU uyarı geçmişi şu anda okunamıyor.")
            if compare:
                comparison = render_order_comparison(first_orders, second_orders,
                                                     first_label=f"{first[0]} → {first[1]}",
                                                     second_label=f"{second[0]} → {second[1]}",
                                                     threshold=threshold, comparison=sku_comparison,
                                                     resolved_skus=resolved_skus)
                table = comparison + "<h2>İlk dönem ayrıntıları</h2>" + table
            if request.path.endswith("/orders-table"):
                return self.respond(200, table, "text/html")
            return self.respond(200, render_orders(
                order_shop, table, show_back=not orders_only,
                start=str(first[0] or ""), end=str(first[1] or ""),
                compare_start=str(second[0] or ""), compare_end=str(second[1] or ""), timezone=order_timezone,
                alert_threshold=alert_threshold, enable_alert_history=alert_history is not None,
                read_only=read_only_orders, enable_order_csv=enable_order_csv,
            ), "text/html")

        def do_GET(self):
            request = urlsplit(self.path)
            if order_source is not None and self.allowed_host() and (
                    request.path in (page_path + "shopify-orders", page_path + "orders-table")
                    or (orders_only and request.path == page_path)):
                return self.order_view(request)
            if orders_only:
                return self.respond(404, "Sayfa bulunamadı.")
            if shopify is not None and self.allowed_host() and self.path in (
                    page_path + "price-batch-recoverable", page_path + "price-batch-history"):
                try:
                    load_batches = (editor.batch_history if self.path.endswith("/price-batch-history")
                                    else editor.recoverable_batches)
                    result = load_batches(*scope)
                    return self.respond(200, json.dumps({"batches": result}), "application/json")
                except PermissionError:
                    return self.respond(403, "Toplu fiyat işlemlerini görme yetkisi yok.")
                except sqlite3.Error:
                    return self.respond(503, "Toplu fiyat kayıtları şu anda okunamıyor.")
            if shopify is not None and self.allowed_host() and self.path == page_path + "price-history":
                try:
                    return self.respond(200, json.dumps({"history": editor.price_history(*scope)}),
                                        "application/json")
                except PermissionError:
                    return self.respond(403, "Mağaza erişimi yok.")
                except sqlite3.Error:
                    return self.respond(503, "Fiyat geçmişi şu anda okunamıyor.")
            if service is not None and self.allowed_host() and self.path == page_path + "mappings":
                try:
                    mappings = service.sku_mappings(actor, tenant, store)
                except PermissionError:
                    return self.respond(403, "Mağaza erişimi yok.")
                except sqlite3.Error:
                    return self.respond(503, "Eşlemeler şu anda okunamıyor.")
                return self.respond(200, json.dumps(dict(mappings=mappings)), "application/json")
            if service is not None and self.allowed_host() and self.path == page_path + "offers":
                try:
                    offers = service.offers(*scope)
                except PermissionError:
                    return self.respond(403, "Mağaza erişimi yok.")
                except sqlite3.Error:
                    return self.respond(503, "Teklifler şu anda okunamıyor.")
                return self.respond(200, json.dumps(dict(offers=offers, today=datetime.now(UTC).date().isoformat())),
                                    "application/json")
            if (self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}" or
                    self.path not in (page_path, page_path + "data")):
                return self.respond(404, "Sayfa bulunamadı.")
            try:
                history = load_history(database, *scope)
            except PermissionError:
                return self.respond(403, "Mağaza erişimi yok.")
            except sqlite3.Error:
                return self.respond(503, "Revizyonlar şu anda okunamıyor.")
            if not history:
                return self.respond(404, "Rapor zinciri bulunamadı.")
            if self.path.endswith("/data"):
                return self.respond(200, _browser_data(history), "application/json")
            current = history[-1]["revision"]
            previous = history[-2]["revision"] if len(history) > 1 else current
            return self.respond(200, render(history, previous, current, live=True, approvals=enable_approvals,
                                            bulk_editor=enable_bulk_editor, shopify_shop=shopify.shop if shopify else None,
                                            show_orders_link=order_source is not None), "text/html")

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    return server, f"http://127.0.0.1:{server.server_port}{page_path}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Yerel canlı finans revizyon ekranı.")
    for name in ("database", "actor", "tenant", "store", "series"):
        parser.add_argument(name)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--enable-approvals", action="store_true")
    parser.add_argument("--enable-bulk-editor", action="store_true")
    parser.add_argument("--shopify-test", action="store_true")
    parser.add_argument("--shopify-orders", nargs=2, metavar=("DB", "SHOP"))
    parser.add_argument("--enable-order-costs", action="store_true")
    parser.add_argument("--enable-alert-history", action="store_true")
    parser.add_argument("--shopify-costs", type=Path)
    parser.add_argument("--shopify-expenses", type=Path)
    parser.add_argument("--shopify-timezone", default="UTC")
    args = parser.parse_args(argv)
    try:
        shopify = None
        if args.shopify_test:
            shopify = ShopifyPrices(os.environ.get("NEXVORA_SHOPIFY_SHOP"),
                                    os.environ.get("NEXVORA_SHOPIFY_ADMIN_TOKEN"),
                                    json.loads(os.environ.get("NEXVORA_SHOPIFY_VARIANTS", "{}")))
        server, url = create_server(args.database, args.actor, args.tenant, args.store, args.series, args.port,
                                    enable_approvals=args.enable_approvals, enable_bulk_editor=args.enable_bulk_editor,
                                    shopify=shopify, order_source=args.shopify_orders, order_costs=args.shopify_costs,
                                    order_expenses=args.shopify_expenses, order_timezone=args.shopify_timezone,
                                    enable_order_costs=args.enable_order_costs,
                                    enable_alert_history=args.enable_alert_history)
    except (LookupError, OSError, sqlite3.Error, OverflowError, ValueError, ZoneInfoNotFoundError) as error:
        parser.exit(1, f"{error}\n")
    with server:
        print(url, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

