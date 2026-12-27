"""Render Shopify snapshots and reconciled contribution."""

from collections import defaultdict
from dataclasses import dataclass
from html import escape
import json

from .engine import summarize

from .revision_view import _money, _table
from .shopify_manual_cost import EXPENSE_FIELDS
from .shopify_order_contribution import Contribution
from .shopify_sku_alerts import DEFAULT_THRESHOLD, compare_skus

_STATUSES = {
    "AUTHORIZED": "Yetkilendirildi", "EXPIRED": "Süresi doldu", "PAID": "Ödendi",
    "PARTIALLY_PAID": "Kısmen ödendi", "PARTIALLY_REFUNDED": "Kısmen iade edildi",
    "PENDING": "Bekliyor", "REFUNDED": "İade edildi", "VOIDED": "Geçersiz",
}


def _cost_form(order, sku, line, date):
    order_id = escape(order["external_id"])
    short_id = escape(order["external_id"].rsplit("/", 1)[-1])
    currency = escape(order["totals"]["current_total"]["currency"])
    return f"""<form class="order-cost-form" data-order-entry="order-cost">
<p>Sipariş {short_id} · {escape(sku)} · {currency}</p>
<input type="hidden" name="order_gid" value="{order_id}">
<input type="hidden" name="line_gid" value="{escape(line)}">
<label>Yürürlük tarihi <input type="date" name="valid_from" value="{date}" max="{date}" required></label>
<label>Birim maliyet ({currency}) <input name="unit_cost" inputmode="decimal" maxlength="32" required></label>
<button type="submit">Maliyeti kaydet</button>
</form>"""


def _expense_form(order):
    order_id = escape(order["external_id"])
    short_id = escape(order["external_id"].rsplit("/", 1)[-1])
    currency = escape(order["totals"]["current_total"]["currency"])
    fields = "".join(
        f'<label>{label} ({currency}) <input name="{name}" inputmode="decimal" maxlength="32" required></label>'
        for name, label in EXPENSE_FIELDS
    )
    return f"""<form class="order-expense-form" data-order-entry="order-expenses">
<p>Sipariş {short_id} · {currency}</p>
<input type="hidden" name="order_gid" value="{order_id}">
{fields}<button type="submit">Giderleri kaydet</button>
</form>"""


@dataclass(frozen=True)
class PeriodTotals:
    count: int
    net_sales: int
    product_cost: int
    expenses: int
    contribution: int


_PERIOD_METRICS = (
    ("Net satış", "net_sales"), ("Ürün maliyeti", "product_cost"),
    ("Giderler", "expenses"), ("Toplam katkı", "contribution"),
)


def _period_totals(contributions):
    orders = []
    product_costs = defaultdict(int)
    for contribution in contributions:
        order = contribution.calculated_order
        if order is not None:
            orders.append(order)
            product_costs[order.currency] += order.product_cost
    return {
        row.currency: PeriodTotals(row.count, row.net_sales, product_costs[row.currency],
                                   row.expenses - product_costs[row.currency], row.contribution)
        for row in summarize(orders)
    }


def _signed_money(value, currency):
    amount = _money(value, currency)
    return "+" + amount if value is not None and value > 0 else amount


def _render_alerts(comparison, threshold, resolved_skus):
    active = [row for row in comparison.alerts if row[0] not in resolved_skus]
    if "TRY" in comparison.changes:
        if comparison.unknown_identity:
            message = "<p>Özet dışı bir siparişte SKU ve varyant kimliği eksik. Bu dönemler için uyarı hesaplanmadı.</p>"
        elif active:
            message = _table(("SKU", "Katkı farkı", "Ana olumsuz etki", "Nedenin TL etkisi"), (
                (sku, _signed_money(delta, "TRY"), reason, _signed_money(impact, "TRY"))
                for sku, delta, reason, impact in active
            ))
        elif comparison.alerts:
            message = "<p>Bu dönemlerde eşik aşan uyarılar çözüldü.</p>"
        else:
            message = "<p>Bu eşikte katkı düşüşü uyarısı yok.</p>"
    else:
        message = "<p>Uyarı için iki dönemde de karşılaştırılabilir TL siparişi gerekli.</p>"
    display_threshold = _money(threshold, "TRY").replace(" TRY", " TL")
    return ('<div id="sku-alerts"><h3>Katkı düşüşü uyarıları</h3>'
            f"<p>Eşik {display_threshold}. İki dönemden herhangi birinde özet dışı siparişte bulunan SKU’lar değerlendirilmez.</p>"
            + message + "</div>")


def _render_sku_changes(comparison, before, after, threshold, resolved_skus):
    sections = []
    reconciliation = []
    for currency, changes in comparison.changes.items():
        total = sum(delta for _, _, delta, _ in changes)
        expected = after[currency].contribution - before[currency].contribution
        reconciliation.append((currency, _signed_money(total, currency), _signed_money(expected, currency),
                               _money(total - expected, currency)))
        gains = sorted((row for row in changes if row[2] > 0), key=lambda row: (-row[2], row[0].sku))
        losses = sorted((row for row in changes if row[2] < 0), key=lambda row: (row[2], row[0].sku))
        offsetting = [row for row in changes if row[2] == 0 and any(
            (row[3].quantity, row[3].net_sales_per_unit, row[3].product_cost, row[3].shared_expenses)
        )]
        tables = []
        headers = ("SKU", "İlk dönem katkısı", "İkinci dönem katkısı", "Katkı farkı", "Satış adedi",
                   "Adet etkisi", "Birim net satış etkisi", "Ürün maliyeti etkisi", "Gider etkisi")
        for title, ranked in (("Katkıyı en çok artıran SKU’lar", gains), ("Katkıyı en çok azaltan SKU’lar", losses),
                              ("Etkileri birbirini dengeleyen SKU’lar", offsetting)):
            if ranked:
                rendered = [
                    (old.sku, _money(old.contribution, currency), _money(new.contribution, currency),
                     _signed_money(delta, currency), f"{old.quantity} → {new.quantity}",
                     _signed_money(effects.quantity, currency), _signed_money(effects.net_sales_per_unit, currency),
                     _signed_money(effects.product_cost, currency), _signed_money(effects.shared_expenses, currency))
                    for old, new, delta, effects in ranked
                ]
                panel = f"<h4>{title}</h4>" + _table(headers, rendered[:5])
                if len(rendered) > 5:
                    panel += "<details><summary>Diğer SKU’lar</summary>" + _table(headers, rendered[5:]) + "</details>"
                tables.append(panel)
        sections.append(f"<h3>{escape(currency)}</h3>" + (
            "".join(tables) if tables else "<p>Bu para biriminde katkısı değişen SKU yok.</p>"
        ))
    summary = (_table(("Para birimi", "SKU farkları toplamı", "Dönem katkı farkı", "Mutabakat farkı"), reconciliation)
               if reconciliation else "<p>İki dönemde de özete giren sipariş olan ortak para birimi yok.</p>")
    return ('<section id="sku-contribution-changes"><h2>SKU bazında katkı farkı</h2>'
            "<p>Net satış ve ortak giderler her siparişte adetlere göre paylaştırılır. "
            "Tarihsel ürün maliyeti kendi SKU’suna yazılır. Yalnız özete giren siparişler kullanılır.</p>"
            "<p>Fark sırasıyla satış adedi, birim net satış, birim ürün maliyeti ve birim gider değişimine ayrılır. "
            "Bir SKU yalnız bir dönemde satıldıysa farkın tamamı adet etkisine yazılır.</p>"
            + _render_alerts(comparison, threshold, resolved_skus)
            + summary + "".join(sections) + "</section>")


def render_order_comparison(first, second, *, first_label, second_label, threshold=10_000, comparison=None,
                            resolved_skus=frozenset()):
    if comparison is None:
        comparison = compare_skus(first, second, threshold)
    before = _period_totals(contribution for _, contribution in first)
    after = _period_totals(contribution for _, contribution in second)
    rows = []
    for currency in sorted(before.keys() | after.keys()):
        for label, metric in _PERIOD_METRICS:
            old = getattr(before[currency], metric) if currency in before else None
            new = getattr(after[currency], metric) if currency in after else None
            delta = new - old if new is not None and old is not None else None
            rows.append((currency, label, _money(old, currency), _money(new, currency),
                         _signed_money(delta, currency)))

    coverage = []
    exclusions = []
    for label, pairs in ((first_label, first), (second_label, second)):
        missing = [(order["external_id"].rsplit("/", 1)[-1], contribution.warning)
                   for order, contribution in pairs if contribution.calculated_order is None]
        coverage.append((label, len(pairs) - len(missing), len(missing)))
        if missing:
            exclusions.append(f"<details><summary>{escape(label)} · Özet dışı siparişler ({len(missing)})</summary>"
                              + _table(("Sipariş ID", "Özet dışı kalma nedeni"), missing) + "</details>")
    table = _table(("Para birimi", "Gösterge", first_label, second_label, "Fark"), rows) if rows else (
        "<p>İki dönemde de katkısı hesaplanabilen sipariş yok.</p>"
    )
    return ('<div id="order-comparison"><h2>Dönem karşılaştırması</h2>'
            "<p>Fark = ikinci dönem − ilk dönem. Çizgi, o para biriminde özete giren sipariş bulunmadığını veya farkın hesaplanamadığını gösterir.</p>"
            + table + _table(("Dönem", "Özete dahil", "Özet dışı"), coverage) + "".join(exclusions) + "</div>"
            + _render_sku_changes(comparison, before, after, threshold, resolved_skus))


def _alert_cells(row):
    return (
        row["recorded_at"][:19].replace("T", " "), row["sku"],
        f'{row["first_start"]} → {row["first_end"]}', f'{row["second_start"]} → {row["second_end"]}',
        _money(int(row["threshold"]), "TRY"), _signed_money(int(row["delta"]), "TRY"),
        row["reason"], _signed_money(int(row["impact"]), "TRY"),
    )


def _alert_action(row):
    key = escape(json.dumps([row[field] for field in
                             ("sku", "first_start", "first_end", "second_start", "second_end")]))
    read = ('<button type="submit" name="action" value="read">Okundu işaretle</button>'
            if row["read_at"] is None else "")
    return (f'<form data-order-entry="alert-status"><input type="hidden" name="key" value="{key}">'
            + read + '<button type="submit" name="action" value="resolve">Çözüldü işaretle</button></form>')


def render_alert_activity(active, history):
    headers = ("Kayıt (UTC)", "SKU", "İlk dönem", "İkinci dönem", "Eşik",
               "Katkı farkı", "Ana olumsuz etki", "Etkinin TL tutarı")
    if active:
        heading = "".join(f'<th scope="col">{head}</th>' for head in (*headers, "Durum", "İşlem"))
        rows = []
        for row in active:
            status = "Okundu" if row["read_at"] else "Okunmadı"
            cells = "".join(f"<td>{escape(value)}</td>" for value in (*_alert_cells(row), status))
            rows.append(f"<tr>{cells}<td>{_alert_action(row)}</td></tr>")
        open_table = f"<table><thead><tr>{heading}</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    else:
        open_table = "<p>Açık SKU uyarısı yok.</p>"
    past_table = _table((*headers, "Durum", "Çözülme (UTC)"), (
        (*_alert_cells(row), "Çözüldü", row["resolved_at"][:19].replace("T", " "))
        for row in history
    )) if history else "<p>Henüz çözülen SKU uyarısı yok.</p>"
    return ('<section id="sku-open-alerts"><h2>Açık SKU uyarıları</h2>' + open_table + "</section>"
            '<section id="sku-alert-history"><h2>SKU uyarı geçmişi</h2>'
            "<p>Son 50 çözülen uyarı. İlk tespit değerleri tanımlı kayıttan gösterilir.</p>"
            + past_table + "</section>")


def render_order_table(orders, contributions=None, *, editable=False, filtered=False):
    if not orders:
        return ("<p>Seçili tarih aralığında sipariş yok.</p>" if filtered else
                "<p>Henüz Shopify test siparişi aktarılmadı.</p>")
    included = []
    excluded = []
    if contributions is None:
        contributions = [Contribution(warning="Katkı kaynakları tanımlanmamış.")] * len(orders)
    for order, contribution in zip(orders, contributions, strict=True):
        total, refund = (order["totals"][key] for key in ("current_total", "refunded"))
        status = _STATUSES.get(order["financial_status"], order["financial_status"] or "Bilinmiyor")
        target = included if contribution.calculated_order is not None else excluded
        target.append((
            order["external_id"].rsplit("/", 1)[-1], order["created_at"][:16].replace("T", " "),
            f"İptal edildi · {status}" if order["cancelled_at"] else status, len(order["lines"]),
            _money(int(total["minor_units"]), total["currency"]),
            _money(int(refund["minor_units"]), refund["currency"]),
            _money(contribution.product_cost, total["currency"]),
            _money(contribution.amount, total["currency"]), contribution.warning,
        ))
    totals = _period_totals(contributions)
    summary = _table(("Para birimi", "Sipariş", "Net satış", "Ürün maliyeti", "Giderler", "Toplam katkı"), (
        (currency, row.count, *(_money(getattr(row, field), currency) for _, field in _PERIOD_METRICS))
        for currency, row in totals.items()
    )) if totals else "<p>Bu aralıkta katkısı hesaplanabilen sipariş yok.</p>"
    headers = ("Sipariş ID", "Oluşturulma (UTC)", "Ödeme durumu", "Kalem", "Güncel toplam", "İade",
               "Ürün maliyeti", "Katkı", "Uyarı")
    table = '<div id="order-summary"><h2>Dönem özeti</h2>' + summary + "</div>"
    if included:
        table += '<div id="included-orders"><h2>Özete dahil edilen siparişler</h2>' + _table(headers, included) + "</div>"
    if excluded:
        table += '<div id="excluded-orders"><h2>Özet dışı siparişler</h2>' + _table(headers, excluded) + "</div>"
    cost_forms = []
    expense_forms = []
    if editable:
        cost_forms = [_cost_form(order, sku, line, date)
                      for order, contribution in zip(orders, contributions, strict=True)
                      for sku, line, date in contribution.missing]
        expense_forms = [_expense_form(order) for order, contribution in zip(orders, contributions, strict=True)
                         if contribution.missing_expenses]
    costs = '<div id="missing-costs"><h2>Eksik SKU maliyetleri</h2>' + "".join(cost_forms) + "</div>" if cost_forms else ""
    expenses = ('<div id="missing-expenses"><h2>Eksik sipariş giderleri</h2>'
                '<p>Her alanı doldurun. Bir gider yoksa 0 girin.</p>' + "".join(expense_forms) + "</div>") if expense_forms else ""
    return (f"<p>{len(orders)} sipariş · {len(included)} dahil · {len(excluded)} özet dışı</p>"
            + table + costs + expenses)


def render_orders(shop, table, *, show_back, start="", end="", compare_start="", compare_end="",
                  timezone="UTC", alert_threshold=DEFAULT_THRESHOLD, enable_alert_history=False, read_only=False,
                  enable_order_csv=False):
    back = '<p><a href="./">Rapor revizyonlarına dön</a></p>' if show_back else ""
    history_link = ('<a href="#sku-open-alerts">Açık uyarılar</a> · '
                    '<a href="#sku-alert-history">Uyarı geçmişi</a>') if enable_alert_history else ""
    restored_label = '<p><strong>Yedekten açılan kopya · Salt okunur</strong></p>' if read_only else ""
    title = "Shopify satıcı CSV pilotu" if enable_order_csv else "Shopify test siparişleri"
    upload = ("""<form id="shopify-orders-upload">
<label>Anonim Shopify sipariş CSV’si <input name="file" type="file" accept=".csv,text/csv" required></label>
<button type="submit">Siparişleri içe aktar</button>
</form><p id="shopify-orders-upload-status" role="status"></p>""" if enable_order_csv else "")
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProfitRadar · {title}</title>
<style>
body{{margin:0;background:#100c20;color:#f6f1ff;font:16px system-ui,sans-serif}}
main{{max-width:1040px;margin:auto;padding:32px 20px}}
section{{background:#1b152d;padding:20px;border-radius:14px;overflow:auto}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;padding:10px;border-bottom:1px solid #594575;overflow-wrap:anywhere}}
a{{color:#dbcaff}}
#order-date-filter fieldset{{display:inline-block;border:1px solid #594575;margin:0 8px 8px 0}}
form[data-order-entry]{{border-top:1px solid #594575;padding:10px 0}}
form[data-order-entry] label{{display:inline-block;margin:0 12px 8px 0}}
</style><main>{back}<h1>{title}</h1>
<p>{escape(shop)} · ProfitRadar</p>
{restored_label}
<section aria-label="Shopify’dan aktarılan siparişler">
{upload}
<form id="order-date-filter">
<fieldset><legend>İlk dönem</legend>
<label>Başlangıç <input type="date" name="start" value="{escape(start)}"></label>
<label>Bitiş <input type="date" name="end" value="{escape(end)}"></label>
</fieldset>
<fieldset><legend>İkinci dönem (isteğe bağlı)</legend>
<label>Karşılaştırma başlangıcı <input type="date" name="compare_start" value="{escape(compare_start)}"></label>
<label>Karşılaştırma bitişi <input type="date" name="compare_end" value="{escape(compare_end)}"></label>
</fieldset>
<label>Katkı düşüşü eşiği (TL)
<input name="alert_threshold" inputmode="decimal" maxlength="32" value="{escape(alert_threshold)}"></label>
<button type="submit">Tarih aralığını uygula</button>
<button type="button" id="clear-order-dates">Tüm tarihler</button>
</form>
<p>Mağaza saati: {escape(timezone)}. Başlangıç ve bitiş günleri dahildir.</p>
<button type="button" id="refresh-orders">Siparişleri yenile</button>
{history_link}
<p id="orders-status" role="status"></p><p id="order-cost-status" role="status"></p><div id="orders-rows">{table}</div>
</section><p>Katkı, vergi hariç sipariş geliri üzerinden sipariş tarihinde geçerli ürün maliyeti ve kayıtlı giderlerle hesaplanır.</p>
</main><script>
const rows = document.querySelector('#orders-rows');
const status = document.querySelector('#orders-status');
const refresh = document.querySelector('#refresh-orders');
const costStatus = document.querySelector('#order-cost-status');
const dateFilter = document.querySelector('#order-date-filter');
function rangeQuery() {{
    const query = new URLSearchParams([...new FormData(dateFilter)].filter(([, value]) => value));
    if (!query.has('compare_start') && !query.has('compare_end')) query.delete('alert_threshold');
    return query;
}}
let activeRange = rangeQuery();
const recordAlerts = {str(enable_alert_history and not read_only).lower()};
let saving = false;
async function loadOrders(range = activeRange, apply = false) {{
    if (refresh.disabled) return;
    refresh.disabled = true;
    try {{
        const query = range.toString();
        const record = recordAlerts && range.has('compare_start') && range.has('compare_end');
        const response = await fetch('orders-table' + (query ? '?' + query : ''), {{
            cache: 'no-store', method: record ? 'POST' : 'GET'
        }});
        if (!response.ok) {{
            if (response.status === 403 || response.status === 409) {{
                rows.replaceChildren();
                delete rows.dataset.snapshot;
            }}
            throw new Error(await response.text());
        }}
        const body = await response.text();
        if (body !== rows.dataset.snapshot) rows.innerHTML = body;
        rows.dataset.snapshot = body;
        if (apply) {{
            activeRange = range;
            const url = new URL(location.href);
            url.search = query;
            history.replaceState(null, '', url);
        }}
        status.textContent = '';
    }} catch (error) {{
        status.textContent = error.message;
    }} finally {{
        refresh.disabled = false;
    }}
}}
rows.addEventListener('submit', async event => {{
    if (!event.target.matches('form[data-order-entry]')) return;
    event.preventDefault();
    if (saving || refresh.disabled) return;
    const form = event.target;
    const data = Object.fromEntries(new FormData(form, event.submitter));
    const action = form.dataset.orderEntry;
    const expense = action === 'order-expenses';
    const alert = action === 'alert-status';
    if (alert) data.key = JSON.parse(data.key);
    saving = true;
    event.submitter.disabled = true;
    try {{
        const response = await fetch(action, {{
            method: 'POST', headers: {{'Content-Type': 'application/json'}}, body: JSON.stringify(data)
        }});
        if (!response.ok) throw new Error(await response.text());
        const {{created}} = await response.json();
        if (alert) {{
            costStatus.textContent = data.action === 'resolve' ? 'Uyarı çözüldü.' : 'Uyarı okundu.';
        }} else {{
            costStatus.textContent = expense
                ? (created ? 'Giderler kaydedildi.' : 'Bu giderler zaten kayıtlı.')
                : (created ? 'Maliyet kaydedildi.' : 'Bu maliyet zaten kayıtlı.');
        }}
        await loadOrders();
    }} catch (error) {{
        costStatus.textContent = error.message;
    }} finally {{
        event.submitter.disabled = false;
        saving = false;
    }}
}});
document.querySelector('#shopify-orders-upload')?.addEventListener('submit', async event => {{
    event.preventDefault();
    if (saving || refresh.disabled) return;
    const form = event.currentTarget;
    const file = form.elements.file.files[0];
    if (!file) return;
    const feedback = document.querySelector('#shopify-orders-upload-status');
    saving = true;
    event.submitter.disabled = true;
    try {{
        const response = await fetch('orders-import', {{
            method: 'POST', headers: {{'Content-Type': 'text/csv'}}, body: file
        }});
        if (!response.ok) throw new Error(await response.text());
        const stats = await response.json();
        feedback.textContent = `${{stats.created}} yeni sipariş · ${{stats.unchanged}} tekrar.`;
        form.reset();
        await loadOrders();
    }} catch (error) {{
        feedback.textContent = error.message;
    }} finally {{
        event.submitter.disabled = false;
        saving = false;
    }}
}});
dateFilter.addEventListener('submit', event => {{
    event.preventDefault();
    if (!saving) loadOrders(rangeQuery(), true);
}});
document.querySelector('#clear-order-dates').addEventListener('click', () => {{
    if (saving || refresh.disabled) return;
    dateFilter.elements.start.value = '';
    dateFilter.elements.end.value = '';
    dateFilter.elements.compare_start.value = '';
    dateFilter.elements.compare_end.value = '';
    loadOrders(rangeQuery(), true);
}});
refresh.addEventListener('click', () => {{ if (!saving) loadOrders(); }});
if (recordAlerts && activeRange.has('compare_start') && activeRange.has('compare_end')) loadOrders();
setInterval(() => {{
    if (!saving && !rows.querySelector('form[data-order-entry]:focus-within')) loadOrders();
}}, 10000);
</script></html>"""
