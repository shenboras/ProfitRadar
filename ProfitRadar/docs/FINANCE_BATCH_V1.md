# Finans hesaplama sözleşmesi v1

[Ortak veri sözleşmelerinin](SHARED_DATA_CONTRACTS.md) ilk çalışan dilimi `profitradar.contracts.calculate_batch(payload)`. JSON ayrıştırıldıktan sonra çağrılır. Girdi tek mağazanın finansal görüntüsüdür. Kimlik alanları tenant/store/batch kapsamını tanımlar. Kimlik doğrulama, erişim kontrolü, kalıcı içe aktarma ve revision işleme platform katmanının sonraki işidir.

Şema sürümü 1. Siparişler indirim sonrası, vergi hariç satış ve kargo geliri, brüt iade ve vergi tutarı taşır. Her gider açıkça belirtilir. İade vergisi sıfır olsa bile alan zorunludur. Parasal girdiler currency ve negatif olmayan minor_units dizgesi olarak taşınır. Katkı negatif olabilir. Tarihli maliyet, siparişin mağaza takvim gününde [valid_from, valid_to) aralığından seçilir. null bitiş açık uçludur.

Geçerli veri mevcut Shopify iade kontrollerinden ve ortak katkı motorundan geçer. Çıktı her para birimi için ayrı Report nesnesidir. Aynı girişin yeniden hesaplanması aynı sonucu verir. Batch kimliği bu aşamada kalıcı tekrar önleme sağlamaz. Eksik alan, tarih boşluğu, çakışan maliyet, uyumsuz para birimi ve mükerrer kimlikler hata verir.

Girdi örneği `tests/fixtures/finance_batch_v1.json`. Eşlik testi aynı finansal olayları bağımsız CSV örneklerinden geçirir.
