# Platform mimarisi

Yerel pilot Python, SQLite ve aynı kod tabanından sunulan tarayıcı ekranıyla çalışır. Tek geliştirici odağında finans, sipariş, maliyet ve uyarı işlevleri mevcut modül sınırlarıyla sürdürülür. Aynı test paketi hesap doğruluğunu ve mağaza erişimini denetler.

Barındırılan pilot için hedef Python modüler monolittir. Kimlik, mağaza, katalog, para, içe aktarım, yetki ve audit ortak katmanda kalır. PostgreSQL, barındırılan müşteri verisi ve tenant gereksinimi değerlendirilirken ele alınır. React istemcisi, mevcut tarayıcı görünümünün karşılayamadığı somut kullanım ihtiyacı ortaya çıktığında yeniden değerlendirilir. Arka plan süreçleri gerektiğinde aynı kod tabanını kullanır.

- **Erişim.** Kimlik sağlayıcısı oturumu doğrular. API ve arka plan işleri tenant, mağaza üyeliği, rol ve entitlement kontrolü yapar. PostgreSQL satır politikaları ve tenant kapsamlı yabancı anahtarlar ikinci sınırdır. Dosya, job, audit ve cache aynı sınırı taşır. Abonelik hakları sunucuda, mevcut çevrimdışı lisans kendi kanalında değerlendirilir.
- **Senkronizasyon.** CSV ve izinli Shopify adaptörleri kanonik kayıt üretir. İş tablosu lease, sınırlı tekrar ve hata durumu taşır. Checkpoint veriyle aynı işlemde ilerler. Bildirimler commit sonrası outbox üzerinden tekilleştirilir.
- **Hesap.** Python Order, Item, engine, ads, products ve leaks kodu ile mevcut testler aday yeniden kullanım yüzeyidir. reports.py ve Aurora engine.py dosya, lisans ve arayüz orkestrasyonuna bağlıdır. Yeni API bu bağımlılıkların dışından saf hesap çağırır. React için tr/en/bg katalogları ve biçimleme kullanılır.
- **Engeller.** Yerel JSON köprüsü sunucu API’si değildir. Yayıncı SQLite defteri mağaza deposu değildir. SKU eşleme, CSV vergi temeli, dönem saat dilimi ve etkili maliyet kaynakları açıklaştırılmalı. SupplierGuard çapraz kod aktarımı yerine onaylı sözleşmeyle katılır.

| Modül | Sahiplik |
|---|---|
| ProfitRadar | Gerçekleşen katkı, rapor ve kayıp bulguları |
| SupplierGuard | Tedarikçi teklifi, değişim sinyali ve kaynak |
| AdProfit | Mevcut reklam hesabının kampanya ve ilişkilendirme görünümü |
| ReturnAnalyzer | Ortak iade olaylarından finansal etki görünümü |
| MarginSimulator | Varsayımlı fiyat ve başabaş senaryosu |
| PriceSpy | İzinli fiyat gözlemi ve kaynak zamanı |
| BulkEditor | Önizleme, açık kullanıcı onayı, kontrollü yazma ve audit |
| StockAlert | Stok gözlemi ve yeniden sipariş tahmini |
| BundleBuilder | Paket bileşenleri ve ortak maliyetle senaryo |
| OrderRouter | Yönlendirme önerisi ve gerekçe |

Öncelikli akış Shopify siparişleri → yürürlük tarihli SKU maliyeti ve sipariş giderleri → katkı karşılaştırması → takip edilebilir uyarı. SupplierGuard verisi mevcut CSV bağdaştırıcısı ve açık SKU eşleme üzerinden maliyet teklifine dönüşebilir. Tedarik teklifi finans hesabına onayla girer. BulkEditor’ın mevcut açık onay ve işlem kayıtları fiyat yazımının parçasıdır.

Pilot işletiminde veri aktarımı, hata teşhisi ve veritabanı yedeğinden geri dönüş aynı işletim akışında belgelenir. Yeni servis veya ürün modülü kararı, ölçülen kullanım ihtiyacı ve sürdürülebilir destek maliyeti üzerinden değerlendirilir.
