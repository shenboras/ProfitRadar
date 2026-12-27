# SupplierGuard maliyet sinyali v1

`profitradar.supplier_signals.SupplierSignals` mevcut pilot üyeliğini ve SQLite altyapısını kullanır. SupplierGuard ayrı geliştirilir. [Sentetik JSON örneği](../tests/fixtures/supplier_signal_v1.json) dışa aktarım sözleşmesini gösterir. İki ürünün canlı dışa aktarımı ayrıca kararlaştırılacak.

1. `map_variant` ile mağaza kapsamında tedarikçi + tedarikçi SKU’su için aday girin. Eşleşme büyük/küçük harfe duyarlı ve birebirdir. Birden fazla aday varsa `unmap_variant` ile yanlış adayı kaldırın. Girdi maliyetleri mağaza varyantının birim ve paket esasına önceden normalize edilmiş olmalı.
2. `receive` sinyali yalnız bir aday bulunduğunda kaydeder. Tekrar aynı event_id ve aynı içerik önceki kaydı döndürür. Aynı kimlikle farklı veri reddedilir. Önizleme eşleşmeyi, kaynak referansını, maliyetleri ve diğer tutarlar sabitken birim katkı etkisini gösterir.
3. `approve` için görülen varyantı, yeni tutarı ve yürürlük gününü açıkça iletin. Eşleme yeniden kontrol edilir. Geçmiş tarih kabul edilmez. Onaylayan aktör ve UTC anı kaydedilir. Pilot erişimi güvenilir çağıranın aktörüne ve mağaza üyeliğine dayanır.
4. `approved_cost` onaylı teklifi CostVersion adayı olarak döndürür. Tüketici eski aralığı kapatıp bunu sözleşme doğrulamasından geçirir. Aktif katalog ve geçmiş raporlar otomatik yazılmaz. Açık uçlu birden fazla aday birlikte uygulanmadan önce aralıkları düzenlenir.

Tutarlar minor_units dizgesidir. Teklif etkisi tahmin olarak ele alınır. Tahmini katkı farkı, kargo ve komisyon gibi diğer girdilerin sabit olduğu varsayımını taşır. Dışa aktarım, onay arayüzü, rol ayrımı ve bildirim bu yerel servis pilotunun dışında.
