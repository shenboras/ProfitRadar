"""Read-only history and exact comparison for a local revision report."""
import argparse
import json
from collections import defaultdict
from contextlib import closing
from html import escape
from pathlib import Path
import sqlite3

from .adprofit import browser_campaigns
from .finance_revisions import FinanceRevisions
from .reader import PRECISION


def load_history(database, actor, tenant, store, series):
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        member = db.execute(
            "SELECT 1 FROM membership WHERE tenant=? AND store=? AND actor=?",
            (tenant, store, actor),
        ).fetchone()
        if member is None:
            raise PermissionError("store access denied")
        return [FinanceRevisions._snapshot(row) for row in db.execute(
            "SELECT * FROM finance_revision WHERE tenant=? AND store=? AND series=? ORDER BY revision",
            (tenant, store, series),
        )]


def _catalog(snapshot):
    groups = defaultdict(dict)
    for row in snapshot["batch"]["cost_versions"]:
        groups[row["variant_id"], row["currency"]][row["valid_from"]] = row
    return groups


def _intervals(versions, boundaries):
    active = None
    for start in boundaries:
        if start in versions:
            active = versions[start]
        if active and active["valid_to"] is not None and start >= active["valid_to"]:
            active = None
        yield int(active["unit_cost"]["minor_units"]) if active else None


def compare(before, after):
    old, new = _catalog(before), _catalog(after)
    costs = []
    for variant, currency in sorted(old.keys() | new.keys()):
        left, right = old.get((variant, currency), {}), new.get((variant, currency), {})
        boundaries = sorted({boundary for row in [*left.values(), *right.values()]
                             for boundary in (row["valid_from"], row["valid_to"]) if boundary is not None})
        ends = boundaries[1:] + [None]
        for start, end, prior, current in zip(
            boundaries, ends, _intervals(left, boundaries), _intervals(right, boundaries), strict=True
        ):
            if prior != current:
                delta = current - prior if current is not None and prior is not None else None
                costs.append((variant, currency, start, end, prior, current, delta))

    def contribution(snapshot):
        return {r["currency"]: r["net_sales"] - r["expenses"] for r in snapshot["reports"]}

    left, right = contribution(before), contribution(after)
    totals = []
    for currency in sorted(left.keys() | right.keys()):
        prior, current = left.get(currency), right.get(currency)
        delta = current - prior if current is not None and prior is not None else None
        totals.append((currency, prior, current, delta))
    return costs, totals


def _money(value, currency):
    if value is None:
        return "—"
    digits = PRECISION[currency]
    whole, fraction = divmod(abs(value), 10 ** digits)
    suffix = f",{fraction:0{digits}d}" if digits else ""
    return f"{'−' if value < 0 else ''}{whole}{suffix} {currency}"


def _table(headers, rows):
    headings = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
                   for row in rows)
    return f"<table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table>"


def _browser_data(history):
    revisions = {}
    for snapshot in history:
        totals = {row["currency"]: str(row["net_sales"] - row["expenses"])
                  for row in snapshot["reports"]}
        fields = ("variant_id", "currency", "valid_from", "valid_to", "unit_cost")
        costs = [{**{key: row[key] for key in fields}, "approval_ref": row.get("approval_ref")}
                 for row in snapshot["batch"]["cost_versions"]]
        revisions[snapshot["revision"]] = dict(costs=costs, totals=totals, batch_id=snapshot["batch"]["batch_id"],
                                               approval=snapshot["approval"], engine_version=snapshot["engine_version"],
                                               campaigns=browser_campaigns(snapshot))
    # Prevent an embedded value from ending the inert JSON script element.
    return json.dumps(dict(revisions=revisions, precision=PRECISION)).replace("<", r"\u003c")


def _selector(name, label, revisions, selected):
    options = "".join(
        f'<option value="{number}"{" selected" if number == selected else ""}>Revizyon {number}</option>'
        for number in revisions
    )
    return f'<label for="{name}">{label}</label><select id="{name}">{options}</select>'


def render(history, before_id, after_id, *, live=False, approvals=False, bulk_editor=False, shopify_shop=None,
           show_orders_link=False):
    revisions = {r["revision"]: r for r in history}
    if before_id not in revisions or after_id not in revisions:
        raise LookupError("finance_revision_unavailable")
    costs, totals = compare(revisions[before_id], revisions[after_id])
    archive = _table(("Revizyon", "Kayıt", "Onay", "Motor"), (
        (r["revision"], r["batch"]["batch_id"], r["approval"] or "İlk kayıt", r["engine_version"])
        for r in history
    ))
    contributions = _table(("Para birimi", "Önce", "Sonra", "Fark"), (
        (code, *(_money(value, code) for value in amounts)) for code, *amounts in totals
    ))
    prices = _table(("Varyant", "Başlangıç", "Bitiş hariç", "Önce", "Sonra", "Fark"), (
        (sku, start, end or "Açık", *(_money(value, code) for value in amounts))
        for sku, code, start, end, *amounts in costs
    )) if costs else "<p>Bu revizyonlarda birim maliyet farkı yok.</p>"
    offers = ('<section><h2>SupplierGuard maliyet teklifleri</h2>'
               '<form id="supplier-import"><label>SupplierGuard raporu <input name="report" '
              'type="file" accept=".csv,text/csv" required></label> '
              '<label>Gözlem tarihi <input name="observed_on" type="date" required></label> '
              '<button type="submit">CSV içe aktar</button></form>'
               '<p id="offer-status" role="status"></p><div id="mapping-issues"></div>'
              '<details><summary>SKU eşlemelerini yönet</summary>'
              '<button type="button" id="refresh-mappings">Eşlemeleri yenile</button>'
              '<p id="mapping-status" role="status"></p><div id="mappings"></div>'
              '<form id="new-mapping"><label>Tedarikçi <input name="supplier" required maxlength="256"></label> '
              '<label>SKU <input name="sku" required maxlength="256"></label> '
              '<label>Varyant <input name="variant" required maxlength="256"></label> '
              '<button type="submit">Eşleme ekle</button></form></details>'
              '<div id="offers"></div></section>' 
              if approvals else '')
    simulator = """<section><h2>MarginSimulator · Satış fiyatı</h2>
<p>Sonra alanında seçili revizyon kullanılır. Tek adet, vergi hariç satış fiyatı.
Kargo geliri ve iade yoktur. Sipariş giderlerini tek adet için girin.</p>
<form id="margin-simulator">
<label>Onaylı SKU ve para birimi <select name="sku" required></select></label>
<label>Satış tarihi <input type="date" name="effective_on" required></label>
<label>Kargo gideri <input name="shipping_cost" inputmode="decimal" value="0" required></label>
<label>Reklam gideri <input name="ads" inputmode="decimal" value="0" required></label>
<label>Diğer gider <input name="other_cost" inputmode="decimal" value="0" required></label>
<label>Sabit komisyon <input name="fixed_fee" inputmode="decimal" value="0" required></label>
<label>Satış üzerinden komisyon (%) <input name="fee_pct" inputmode="decimal" value="0" required></label>
<label>Hedef katkı oranı (%) <input name="target_pct" inputmode="decimal" value="20" required></label>
<button type="submit">Fiyatları hesapla</button>
</form>
<p id="margin-status" role="status"></p><div id="margin-results"></div>
<div id="price-spy" hidden><h3>PriceSpy · Rakip fiyatları</h3>
<p>Vergi ve kargo hariç birim fiyat. Fark, rakip fiyatı eksi senaryo eşiğidir.</p>
<div id="competitor-prices"></div></div></section>""" if live else ""
    target = f"Shopify test mağazası · {shopify_shop}" if shopify_shop else "Yerel katalog"
    editor = f"""<section id="bulk-editor" hidden><h2>BulkEditor · {escape(target)}</h2>
<button type="button" id="price-preview">Fiyat önerisini önizle</button>
<p id="price-status" role="status"></p><div id="price-draft"></div>
<div id="price-confirm" hidden><label><input type="checkbox" id="confirm-local-price">
Bu fiyatı {escape(target)} hedefine uygulamayı onaylıyorum.</label>
<button type="button" id="price-apply">{"Onayla ve Shopify fiyatını uygula" if shopify_shop else "Onayla ve yerel fiyatı uygula"}</button></div>
</section>""" if live and bulk_editor else ""
    price_history = """<section id="shopify-history"><h2>Shopify fiyat geçmişi</h2>
<button type="button" id="load-price-history">Geçmişi yenile</button>
<p id="history-status" role="status"></p><div id="history-rows"></div>
<div id="restore-draft" hidden><p id="restore-details"></p>
<label><input type="checkbox" id="restore-confirm"> Shopify test fiyatını geri almayı onaylıyorum.</label>
<button type="button" id="restore-apply" disabled>Onayla ve eski fiyatı uygula</button></div>
</section>""" if live and shopify_shop else ""
    batch_editor = """<section id="shopify-batch"><h2>Shopify toplu fiyat değişikliği</h2>
<p>MarginSimulator'da hesapladığınız SKU'ları ekleyin. Bir SKU doğrulanamazsa sonraki fiyatlar gönderilmez.</p>
<button id="queue-price-scenario" type="button" disabled>Hesaplanan SKU’yu listeye ekle</button>
<button id="reset-price-queue" type="button">Listeyi temizle</button>
<button id="preview-price-batch" type="button" disabled>Toplu önizle</button>
<p id="batch-size" role="status">0 SKU seçildi.</p><p id="batch-status" role="status"></p>
<div id="batch-preview"></div><div id="batch-confirm" hidden>
<label><input type="checkbox" id="batch-approval"> Listelenen fiyatları Shopify test mağazasına göndermeyi onaylıyorum.</label>
<button id="apply-price-batch" type="button" disabled>Onayla ve toplu fiyatları uygula</button></div>
<div id="batch-results"></div>
<h3>Yarım kalan işlemler</h3><button id="refresh-batch-recovery" type="button">İşlemleri yenile</button>
<p id="batch-recovery-status" role="status"></p><div id="batch-recovery"></div>
<h3>Toplu işlem geçmişi</h3>
<p>Son 20 onayın SKU bazındaki sonuçları.</p>
<button id="refresh-batch-history" type="button">Geçmişi yenile</button>
<p id="batch-history-status" role="status"></p><div id="batch-history-rows"></div></section>""" if live and shopify_shop else ""
    orders_link = '<p><a href="shopify-orders">Shopify test siparişleri</a></p>' if show_orders_link else ""
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nexvora Commerce · Rapor revizyonları</title>
<style>
body{{margin:0;background:#100c20;color:#f6f1ff;font:16px system-ui,sans-serif}}
main{{max-width:1040px;margin:auto;padding:32px 20px}}
section{{background:#1b152d;padding:20px;margin:16px 0;border-radius:14px;overflow:auto}}
h2{{margin-top:0}} table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;padding:10px;border-bottom:1px solid #594575;overflow-wrap:anywhere}}
p{{color:#ddd1ef}} a{{color:#dbcaff}}
#margin-simulator{{display:flex;flex-wrap:wrap;gap:12px;align-items:end}}
#margin-simulator label{{display:grid;gap:4px}}
.selectors{{display:flex;align-items:center;gap:12px;flex-wrap:wrap}}
select{{background:#261c3e;color:inherit;border:1px solid #79619e;border-radius:8px;padding:8px;font:inherit}}
</style><main><h1>Rapor revizyonları</h1>
{orders_link}
<div class="selectors" data-live="{str(live).lower()}">{_selector("before", "Önce", revisions, before_id)}
{_selector("after", "Sonra", revisions, after_id)}</div>
<p id="comparison" role="status">Revizyon {before_id} → {after_id} · Fark = sonra − önce</p>
<section><h2>Katkı karşılaştırması</h2><div id="contributions">{contributions}</div></section>
<section><h2>AdProfit · Kampanya katkı farkı</h2>
<p>Kampanya satırları mağaza katkısının dağılımıdır. Kampanyası bilinmeyen siparişler ayrı gösterilir.</p>
<div id="adprofit"></div></section>
<section><h2>Birim maliyet değişimleri</h2><div id="prices">{prices}</div></section>
<p id="live-status" role="status"></p>
{simulator}
{editor}
{batch_editor}
{price_history}
{offers}
<section><h2>Revizyon geçmişi</h2><div id="archive">{archive}</div></section></main>
<script type="application/json" id="revision-data">{_browser_data(history)}</script>
<script>{Path(__file__).with_name("revision_view.js").read_text(encoding="utf-8")}</script></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description="Kalıcı finans revizyonlarını HTML olarak göster.")
    for field in ("database", "actor", "tenant", "store", "series"):
        parser.add_argument(field)
    parser.add_argument("before", type=int, nargs="?")
    parser.add_argument("after", type=int, nargs="?")
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        history = load_history(args.database, args.actor, args.tenant, args.store, args.series)
        if not history:
            raise LookupError("finance_revision_unavailable")
        latest = history[-1]["revision"]
        previous = history[-2]["revision"] if len(history) > 1 else latest
        html = render(history, previous if args.before is None else args.before,
                      latest if args.after is None else args.after)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(html)
    except (LookupError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
