# Nexvora / ProfitRadar

## Proje devri

ProfitRadar tek geliştiriciyle sürdürülür. Türkçe iletişim kur. Kodda İngilizce adlar kullan. Düşük bütçeyi, MacBook M1 Pro ve Python 3.14 ortamını dikkate al. Komutları ve önemli kararları kısa açıklamalarla aktar.

Geliştirme işlerini [ürün yol haritasındaki](docs/PRODUCT_ROADMAP.md) sıraya göre küçük ve uçtan uca doğrulanabilir adımlarda ele al. Öncelik mevcut Shopify pilotu, finansal doğruluk ve bakım kolaylığıdır. SupplierGuard çıktısı geldiğinde mevcut CSV sözleşmesiyle doğrulanır. ProfitRadar doğrulamalarında repodaki test verileri ve yerel maliyet girişi kullanılabilir.

**Yeniden başlangıç kararı** — Eski 0.1 ve 0.2 paketleri deneysel prototiplerdir. 0.3 çalışması durduruldu. Yeni v0.1'i sıfırdan geliştir. Eski prototiplerin kodunu taşıma. InvoiceFlow ayrı bir projedir. Mevcut kullanıcı dosyalarını incele ve koru.

## İlk teslimat • v0.1

Python standart kütüphanesiyle yerel çalışan sipariş katkısı hesaplama motoru, standart CSV okuyucu, komut satırı, örnek veriler, otomatik testler ve Türkçe README hazırla. İlk aşamada API, arayüz, Shopify bağlantısı, veri tabanı veya lisans sistemi ekleme. Küçük, ayrı test edilebilir modüller kullan. Para hesabını dosya okuma ve sunum kodundan ayır. Fonksiyonlara tip açıklamaları ekle. Finansal değerlerde float kullanma.

Önerilen UTF-8 CSV sözleşmesi, bir mağaza ve sipariş başına tek satır içerir.

```csv
order_id,date,currency,sales,shipping_income,refund,product_cost,shipping_cost,fees,ads,other_cost
A-1001,2026-12-01,EUR,100,5,0,45,8,3,15,0
A-1002,2026-12-02,EUR,55,0,0,37,7,2,12,0
A-1003,2026-12-03,EUR,80,0,20,32,6,2,10,2
A-1004,2026-12-04,EUR,65,0,65,0,7,1,5,4
A-1005,2026-12-05,EUR,150,10,0,70,12,5,25,3
A-1006,2026-12-06,EUR,45,0,0,25,6,2,12,0
```

- Satış indirim sonrası, iade öncesi, satış vergisi ve kargo hariçtir. İade aynı vergi bazında pozitif tutardır. Ürün maliyeti geri kazanılan stok düşüldükten sonraki toplamdır. Reklam gideri yalnız o siparişe ayrılan paydır.
- Net satış = sales + shipping_income − refund. Değişken gider = product_cost + shipping_cost + fees + ads + other_cost. Katkı = net satış − değişken gider. Sabit gider ve gelir vergisi kapsam dışı. Sonuca net kâr deme.
- Her para birimini ayrı raporla. Kur dönüşümü yapma. Katkı oranı = toplam katkı / toplam net satış × 100. Sıfır paydada oran tanımsızdır. Yalnız sunumda yuvarla.
- Boş gideri sıfır sayma. Mükerrer sipariş, bozuk tarih, geçersiz para birimi, negatif girdi, fazla ondalık, eksik alan ve satış artı kargoyu aşan iadede açıklayıcı hata ver. Hatalı dosyadan sessizce kısmi rapor üretme. Negatif hesaplanan katkı geçerlidir.
- Örnek kabul sonucu 425 EUR net satış, 358 EUR değişken gider, 67 EUR katkı, %15,76 oran. İki zararlı sipariş toplamı −20 EUR. A-1006 başabaş.
- Örnek toplamları ve sınır durumlarını bağımsız beklenen değerlerle test et. Testleri ve CLI örneğini çalıştır. Başarısız veya doğrulanamayan kontrolleri açıkça belirt. Gerçek müşteri verilerini depoya ekleme.

## Sonraki sürümler

v0.2 Shopify CSV ve SKU maliyet eşleştirme, v0.3 Türkçe/İngilizce/Bulgarca arayüz, v0.4 ürün kârlılığı, v0.5 reklam analizi, v0.6 Excel ve PDF, v0.7 lisanslama, v0.8 güvenlik ve performans, v0.9 pilot, v1.0 ticari sürüm. Bu sıra yol haritasıdır. Kullanıcının o an istediği kapsamda çalış.
