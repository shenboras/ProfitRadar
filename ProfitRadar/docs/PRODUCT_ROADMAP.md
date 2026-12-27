# Ürün yol haritası

Nexvora Commerce tek geliştiriciyle ilerler. İlk ticari dilim, Shopify satıcısının ProfitRadar’da sipariş katkısını görebilmesi, düşüşün hangi SKU’dan kaynaklandığını anlayabilmesi ve uyarıyı takip edebilmesidir. Temmuz 2027 sürdürülebilir abonelik geliri ve 10 bağımsız ücretli müşteri hedefleri korunur. 29/69/149 USD fiyatları doğrulanmayı bekleyen hipotezlerdir.

## Bugünkü durum

Yerel pilotta Shopify test siparişi aktarımı, tarihsel SKU maliyeti ve gider girişi, iki dönem karşılaştırması, SKU etkileri ve uyarı geçmişi var. Sipariş aktarımından gider girişine, dönem farkına, uyarının çözülmesine ve yedekten geri dönüşe kadar olan akış tek bir yerel kabul provasıyla sınanır. [Pilot kullanım kılavuzu](REVISION_VIEW.md). Nexvora Test mağazasında tek siparişle canlı kabul tamamlandı. Operatör ilk aktarımda 1, tekrarda 0 yeni sipariş ve beklenen katkıyla birebir eşleşme bildirdi. Prova Shopify satış ve vergi tutarlarıyla 40 TL sentetik birim maliyet ve 25 TL sentetik sipariş gideri kullandı. Fiyat yazımı ve geri alma için daha önce doğrulanan test mağazası akışları ayrı durur.

SupplierGuard CSV bağlantısı mevcut. Yeni örnekler geldiğinde eksik eşleme, tekrar aktarım ve katkı farkı doğrulanır. Bu arada pilot, repodaki örnek veriler ve yerel maliyet girişiyle ilerler.

## Sıradaki işler

| Sıra | İş | Kabul ölçütü |
|---|---|---|
| Tamamlandı | Shopify test siparişiyle salt okunur canlı kabul | İlk aktarım 1, tekrar 0 yeni sipariş. Sentetik maliyet ve giderle hesaplanan katkı beklenen tutarla eşleşti. |
| Tamamlandı | Pilot başlangıcını ve bakımı sadeleştirme | Tek menüden kurulum, aktarım, yedek ve salt okunur geri yükleme açılır. Yerel kabul verisiyle siparişler, katkı raporu ve uyarı durumları ayrı kopyada doğrulandı. [Pilot kılavuzu](SHOPIFY_PILOT.md) |
| Hazırlık tamamlandı | Küçük satıcı pilotu ve ödeme isteği doğrulaması | İlk oturum akışı ve 7 günlük takip ölçütleri hazır. Demo uyarısı ile satıcının anonim CSV’sinde doğrulanan katkı bulgusu ayrı kaydedilir. Anonim Shopify CSV’den otomatik uyarıya kadar akış örneklerle doğrulandı. İlk satıcı oturumu ve ödeme kanıtı açık. [Satıcı pilot planı](../pilot/shopify-satici.md) |

## Sonraki kapsam

Müşteri talebi ve destek maliyeti doğrulandığında barındırılan çok mağazalı kullanım, abonelik ve ilave entegrasyonlar değerlendirilir. WooCommerce bağlantısı, yeni ürün modülleri ve AI açıklamaları bu ilk pilotun kapsamı dışında tutulur. Mevcut Python hesapları, SQLite pilotu ve tarayıcı ekranı öncelikli bakım yüzeyidir. Yeni işleri küçük, sıralı ve otomatik testle doğrulanabilir dilimlere bölmek tek geliştiricinin bakım yükünü sınırlar.
