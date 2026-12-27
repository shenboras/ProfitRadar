# Nexvora Commerce vizyonu

Temmuz 2027 hedefi sürdürülebilir abonelik geliri. İlk ticari eşik, ekip dışından düzenli ödeme yapan 10 müşteri. İlk segment, maliyet bilgilerini sağlayabilen Shopify satıcıları. İlk değer önerisi, Shopify siparişlerinden doğrulanabilir katkı hesabı üretmek ve katkı düşüşüne neden olan SKU’ları görünür kılmak.

Tek geliştirici işletim modelinde ilk ürün odağı ProfitRadar’dır. Maliyet bilgisi yerel girişle veya desteklenen CSV’yle alınabilir. SupplierGuard, aynı akışa ek bir maliyet kaynağı sağlar. İlk pilot ve ücretli kullanım denemesi için yerel maliyet girişi ve mevcut CSV araçları kullanılabilir.

| Kaynakta doğrulanan | Kanıt |
|---|---|
| Aurora 1.3 yerel masaüstü pilotu | `profitradar/__init__.py` ve ayrı AuroraDesktop ağacındaki `app.js`, `bridge.js`, `Main.swift`, `windows/Host.cs`. İncelenen kaynaklarda React veya barındırılan HTTP API bulunmadı. |
| Python finans işlevleri | `engine.py` katkı, `reader.py` standart CSV, `shopify.py` Shopify CSV, `costs.py` tarihli maliyet, `products.py` tahmini SKU katkısı, `ads.py` siparişe atanmış reklam, `leaks.py` kayıp tespiti. |
| Dağıtım ve sunum | `export.py` Excel/PDF, `licensing.py` çevrimdışı lisans, `i18n.py` Türkçe/İngilizce/Bulgarca. Aurora ağırlıklı olarak Türkçe. |
| Shopify ve katkı uyarısı için yerel pilot | `profitradar/shopify_order_sync.py`, `shopify_order_contribution.py`, `shopify_sku_alert_history.py` ve ilgili testler. Test siparişlerini alma, katkı karşılaştırması ve uyarı takibi kaynakta mevcut. Nexvora Test mağazasında tek siparişle canlı aktarım ve sentetik maliyetle katkı kontrolü operatör tarafından doğrulandı. |
| SupplierGuard ayrı proje | ProfitRadar’daki `profitradar/supplier_import.py` ve `tests/fixtures/supplierguard_report.csv` mevcut CSV entegrasyonuna temel sağlar. Yeni SupplierGuard çıktısıyla ortak kabul testi dosyalar ulaşınca yapılır. |

Fiyat hipotezleri Free sınırlı manuel analiz, Starter 29 USD/ay, Growth 69 USD/ay, Business 149 USD/ay. Ödeme isteği, edinme maliyeti, ikinci dönem kullanımı, doğrulanmış finansal fayda ve destek süresi ölçülecek. Gerçekleşmiş kayıp ile tahmini risk ayrı izlenecek.

Farklılaşma, sürekli ve izinli veri erişimi, tarihsel maliyet, denetlenebilir finans hesabı ve onaylı işlemlere dayanır. AI, kaynak veriye ve hesap sürümüne referans veren isteğe bağlı açıklama katmanıdır. Kullanım maliyeti ve etkisi ölçülür. Finans hesabı, izin ve yazma kararı deterministik çalışır.

Bu belge ürün odağını ve mevcut pilot kapsamını açıklar. Ücretli kullanım ve fiyat hipotezleri doğrulama bekliyor.
