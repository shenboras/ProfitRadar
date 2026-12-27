# Ortak veri sözleşmeleri

Taslak v1. JSON sınırında sürümlü şemalar ve opak kimlikler. Tenant ve mağaza kapsamı oturum veya kayıtlı bağlantıdan sunucuda türetilir. Desteklenmeyen sürüm incelemeye alınır.

| Kayıt | Alanlar ve kurallar |
|---|---|
| EventEnvelope | schema_version, event_id, event_type, tenant_id, store_id, source, external_id, source_revision, occurred_at, ingested_at, correlation_id |
| Money | currency ve işaretli minor_units tam sayı dizgesi. Kesin Python int/Fraction veya Decimal. Sıfır ve missing ayrı. |
| ImportBatch | batch_id, content_digest, source_ref, scope, state, accepted_count, rejected_count, errors, cursor_before/after |
| Order / OrderLine / FinancialEvent | Mağaza kapsamlı dış kimlik, revision, para, adet, UTC olay zamanı, mağaza takvim günü, tax_basis, tutar kalemleri ve kaynak. İade ve stok dönüşü orijinal olayı referanslar. |
| CostVersion | variant_id, currency, unit_cost, valid_from dahil, valid_to hariç, recorded_at, source_ref, approval_ref. Aynı mağaza ve varyant için aralıklar çakışmaz. |
| SupplierCostChange | supplier_id, supplier_sku, eski/yeni teklif, para birimi, observed_at ve kaynak. Eşleme açık ve sürümlü. |
| CalculationSnapshot | calculation_id, engine_version, input revisions, cost_version_ids, window, currency, completeness, rounding_policy, attribution_version, supersedes |
| Finding / Scenario | rule_version, subject_id, window, snapshot, kind, status, evidence_refs. Senaryoda varsayım ve tahmini tutar. |
| PriceChangeProposal / AuditRecord | Hedef varyant, mevcut fiyat/revision, yeni fiyat, süre, onaylayan aktör ve intent_id. Audit, aktör/kapsam/işlem/zaman/sonuç ve gerekirse önceki/yeni değer içerir. |

İçe aktarma anahtarı tenant/store/source/entity_type/external_id/source_revision. Aynı kimlik ve aynı içerik yeniden işlendiğinde sonuç değişmez. Aynı revision ve farklı içerik karantinaya alınır. Geçerli yeni revision önceki olayı referanslar. Dosya özeti ile satır kimliği farklı tekrar türlerini yakalar. Hata, önceki geçerli görüntüyü bozmaz.

Net satış, indirim sonrası vergi hariç satış + müşteriden alınan kargo − aynı esastaki iade. Katkı, net satış − geri kazanım sonrası COGS − diğer değişken giderler. Eksik veri sıfırla doldurulmaz. Tamamlanmamış hesap açıkça işaretlenir. Para birimleri ayrı kalır, sıfır paydada oran tanımsızdır.

Gerçekleşen olay tek defa hesaba katılır. SKU, kampanya ve iade görünümleri aynı olaya bakar. Atanan ve atanmayan tutarların toplamı kaynakla eşleşir. Gerçekleşen kayıp, tahmini risk ve senaryo ayrı metriklerdir. Uyarı anahtarı tenant/store/rule_version/subject/window.

BulkEditor yazmadan önce rol, hak, süre, fiyat ve revision kontrolü yapar. Değişen teklif yeniden onay gerektirir. Sonucu belirsiz yazım tekrar edilmeden önce mağaza ile mutabakat yapılır. Audit kaydında token ve gereksiz kişisel veri tutulmaz.
