# SupplierGuard v0.2 • Hazırlık taslağı

**Durum:** Alan eşleme, geçerlilik tarihi ve eşik önerileri 26 Aralık 2026'da onaylandı. Üçü de, sonradan onaylanan çok tedarikçi istisnası ve Türkçe Excel biçimiyle birlikte tamamlandı; geçerli kuralları docs/V02.md'dedir. Alan eşleme yalnız uydurma Shopify dosyalarıyla denendi. Gerçek dosyayla doğrulamak için aşağıdaki bilgiler bekleniyor. Tablodaki diğer konular hâlâ öneridir.

## 1. Satıcıdan istenecek bilgiler

Yalnız sütun adları ve aşağıdaki yanıtlar yeterli. Ürün adı, gerçek fiyat, müşteri bilgisi, parola veya API anahtarı istemeyin.

| Dosya | İlk satır (sütun adları) |
|---|---|
| Mağaza dışa aktarımı | … |
| Tedarikçi fiyat listesi | … |

1. Mağaza hangi sistemde? Örneğin Shopify, WooCommerce, pazar yeri.
2. Tedarikçi listesi hangi biçimde geliyor? CSV, Excel, PDF veya e-posta.
3. Ayırıcı virgül mü, noktalı virgül mü? Fiyat 12.50 mi, 12,50 mi yazılıyor? Binlik ayırıcı var mı?
4. Mağazadaki ürünle tedarikçideki ürünü bağlayan kod hangisi? İki dosyada harfi harfine aynı mı?
5. Kodlarda boşluk, eğik çizgi veya Türkçe harf var mı? Gerçek kodu değil, uydurma bir benzerini yazın.
6. Tedarikçi fiyatı tek adet için mi, paket için mi? Paket adedi dosyada yazıyor mu?
7. Fiyatlar hangi para biriminde? KDV dahil mi, hariç mi? İki dosyada aynı mı?
8. Listenin hangi tarihten itibaren geçerli olduğu nerede yazıyor? Kampanyaların başlangıç ve bitiş tarihi var mı?

## 2. Bilinen mağaza alanlarıyla ilk karşılaştırma

Kaynak: Shopify ve WooCommerce'in resmî belgeleri, 26 Aralık 2026. Shopify alan anlamları arama özetinden alındı; sayfanın kendisi okunamadı. Sütun adları ve ek görsel satırları Shopify'ın yayımladığı örnek dosyalarda görüldü. Orada sütunlar Variant SKU, Variant Price ve Variant Compare At Price adını taşıyor; güncel dışa aktarımda farklı olabilir. Gerçek dosya başlıkları gelince ikisi de yeniden doğrulanmalı.

| v0.1 alanı | Shopify | WooCommerce | Açık nokta |
|---|---|---|---|
| variant_id | Ayrı karşılığı doğrulanmadı | ID | Kimlik olarak ne kullanılacak? |
| supplier_sku | SKU | SKU | Mağaza SKU'su tedarikçi SKU'su ile aynı olmayabilir |
| regular_price | Compare-at price doluysa o, boşsa Price | Regular price | Shopify'da alan adı yanıltıcı |
| sale_price | Compare-at price doluysa Price, boşsa kampanya yok | Sale price | WooCommerce'te kampanya tarihleri ayrı sütunlarda |
| cost | Cost per item | Belgede karşılığı bulunmadı | Maliyet tedarikçi dosyasından gelmeli |
| store_id, supplier_id, unit, pack_size, currency | Karşılığı doğrulanmadı | Karşılığı bulunmadı | Kullanıcı açıkça vermeli |

**Neden otomatik eşleme yapılmamalı:** Shopify'da Price güncel satış fiyatıdır, Compare-at price indirim öncesi fiyattır. Price alanını normal fiyat, Compare-at price alanını kampanya fiyatı saymak ters sonuç verir. WooCommerce'te süresi geçmiş bir kampanya fiyatı da dosyada durabilir. v0.1 dolu kampanya fiyatını aktif sayar.

## 3. Ekipçe verilecek kararlar

| Konu | Öneri | Gerekçe |
|---|---|---|
| Alan eşleme | Kullanıcının bir kez hazırladığı açık eşleme dosyası. Eksik, yinelenen veya bilinmeyen sütunda dur | Tahmin yasağı korunur, her ay aynı dosya kullanılır |
| Dosyada olmayan alanlar | Mağaza, tedarikçi, birim ve para birimi eşleme dosyasında sabit değer olarak verilebilsin. Paket adedi yalnız bütün ürünlerde aynıysa sabit olsun | Yanlış paket adedi marjı doğrudan bozar |
| Geçerlilik tarihi | Eşlemeli kullanımda önceki ve güncel liste için tarih zorunlu olsun. Önceki tarih güncelden eski değilse dur | v0.1 dosyaların yer değiştirdiğini anlayamıyor |
| Eşikler | Varsayılan %5 ve %20 kalsın, çalıştırırken değiştirilebilsin. Kullanılan değer ekranda gösterilsin | Her satıcının marj hedefi farklı |
| Virgüllü ondalık ve noktalı virgül | Yalnız eşleme dosyasında açıkça belirtilirse kabul edilsin | 1.250 yazımı iki farklı tutar anlamına gelebilir |
| Kampanya tarihleri | Pilot satıcı kullanıyorsa ekle, yoksa sonraya bırak | Gereksiz kapsamı önler |

Ortak CSV alanlarının anlamı değişecekse karar Müstecep ile birlikte verilir.

## 4. Taslak kabul ölçütleri

- Eşleme kullanılmadığında v0.1 davranışı ve mevcut kabul testleri değişmez.
- Eşlenen örnek dosya, aynı verinin v0.1 biçimiyle bayt bayt aynı raporu üretir.
- Belirsiz sütun, birim, paket, para birimi veya tarih bütün çalıştırmayı durdurur ve eski raporu korur.
- Eşik sınırları özel eşiklerle de yuvarlamadan önce, kesin karşılaştırılır.
- Örnekler sentetiktir. Pilotta 100 gerçek varyant elle doğrulanır; yanlış otomatik eşleşme hedefi sıfırdır.

Arayüz, ek diller, ağ bağlantısı, mağazaya yazma ve otomatik fiyat değişimi bu sürümün dışında kalır.

## Kaynaklar

- https://help.shopify.com/en/manual/products/import-export/using-csv
- https://github.com/shopifypartners/product-csvs
- https://woocommerce.com/document/product-csv-importer-exporter/
