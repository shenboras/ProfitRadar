# ProfitRadar Shopify pilotu

Masaüstündeki Nexvora klasöründe **ProfitRadar-Pilot.command** dosyasını açın. Menü sipariş ekranını açar, Shopify test siparişlerini aktarır, yedek oluşturur veya bir yedeği ayrı kopyada açar. İlk çalıştırmada yerel pilot veritabanı hazırlanır.

## İlk sipariş ve katkı

1. **Shopify test siparişlerini aktar** seçeneğini açın. Nexvora Test mağazasına kurulu uygulamada `read_orders` izni verilmeli ve test siparişi bulunmalı. Client ID ve Client Secret’ı Terminal’e girin. İlk okuma ve tekrar aktarım sayıları ekranda çıkar. Aktarımı durdurmak için Control+C’ye basın.
2. **Sipariş ekranını aç** seçeneğine dönün. Eksik SKU maliyetini yürürlük tarihiyle, eksik sipariş giderlerini ise ilgili sipariş için kaydedin. Bir gider yoksa ilgili kutuya 0 girin. Katkı ancak gerekli girdiler doğrulanınca hesaplanır.
3. İki dönem için başlangıç ve bitiş tarihlerini seçin. Katkı farkı, SKU etkileri ve uyarı geçmişi aynı ekrandadır. Açık uyarılar okundu olarak işaretlenebilir veya çözülen uyarılar geçmişe taşınabilir.

## Yedek ve geri dönüş

- **Yedek oluştur** seçeneği `ProfitRadar-Yedekleri` altında yeni bir klasör oluşturur. Yedek Shopify sipariş pilotunun SQLite veritabanını, mevcut SKU maliyeti ve sipariş gideri CSV’lerini, mağaza saat dilimini ve bütünlük kontrol bilgilerini içerir. Arşiv SQLite dosyası, canlı dosyadan SQLite yedekleme yöntemiyle alınır.
- **Yedeği ayrı kopyada aç** seçeneğinde yedek numarasını girin. Araç bütünlük kontrolünden sonra `ProfitRadar-Geri-Yukleme` altında yeni bir çalışma dizini açar. Siparişler, seçilen dönemin katkı raporu ve uyarı durumları bu kopyadan okunur. Ekran salt okunurdur ve mevcut pilot veritabanının üzerine yazılmaz.
- Daha eski bir kopyayı incelemek istediğinizde aynı menüden ilgili yedeği seçebilirsiniz. Yedekler Shopify kimlik bilgilerini ve ayrı tutulan Shopify fiyat provası veritabanını kapsamaz.

[Bölüm ayrıntıları ve yerel kabul provası](REVISION_VIEW.md)

Bir Shopify satıcısıyla ilk görüşmeyi yürütmek için [satıcı pilot planını](../pilot/shopify-satici.md) ve [oturum formunu](../pilot/shopify-satici-oturum.md) kullanın.

## Satıcı CSV’sini katkı uyarısına bağlama

**ProfitRadar-Pilot.command → Satıcı CSV pilotunu aç → Siparişleri içe aktar** yolunu kullanın. Bu seçim ayrı bir `ProfitRadar-Satici-CSV-Pilotu` klasörü ve ayrı sipariş veritabanı açar. Shopify kimlik bilgisi gerektirmez. Bir pilot klasörünü tek satıcı için kullanın.

UTF-8 ve virgülle ayrılmış Shopify ihracından yalnız şu sütunları bırakın. Başlıkları ve sipariş kodlarını dönemler arasında sabit tutun.

```text
Name,Created at,Currency,Subtotal,Shipping,Taxes,Total,Refunded Amount,Financial Status,Cancelled at,Lineitem sku,Lineitem quantity
```

İsteğe bağlı sütunlar `Lineitem id`, `Lineitem price`, `Discount Amount` ve `sales_basis`. Müşteri alanları ve diğer ek sütunlar bulunan dosya kabul edilmez. `Created at` saat dilimi ofseti içermeli. Siparişin ilk satırında vergi, kargo, iade ve toplam tutarları eksiksiz bulunmalı. Sonraki kalem satırlarında sipariş kodunu koruyun. Aynı SKU ve adetten oluşan birden fazla satır varsa ayrı `Lineitem id` değerleri kullanın. En fazla 2 MiB boyutunda dosya yükleyin. [Örnek anonim Shopify CSV’si](../tests/fixtures/shopify_seller_orders_anonymous.csv)

Ürün maliyetini yürürlük tarihiyle ve sipariş giderlerini ekrandan girin. Hazır maliyet ve gider CSV’leri aynı pilot klasörüne `ProfitRadar-SKU-Maliyetleri.csv` ve `ProfitRadar-Siparis-Giderleri.csv` adlarıyla konabilir. Gider dosyasındaki `order_id`, yüklenen CSV’nin `Name` değeridir. İade, iptal, ödenmemiş sipariş veya tutar mutabakatı gereken siparişler uyarı hesabına girmez. Dönem karşılaştırmasına dahil olabilen TL siparişlerinden katkı farkı ve uyarı oluşturulur.

Tekrar yükleme değişmeyen siparişi çoğaltmaz. Aynı sipariş koduyla farklı içerik gelirse aktarım bütünüyle durur ve mevcut kayıt korunur. Ham CSV içeriği veritabanına yazılmaz.
