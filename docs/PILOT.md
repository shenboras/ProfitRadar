# Pilot satıcı bulma ve deneme notları

Bu belge ekip içindir. Satıcıya gönderilecek metin ayrı bir belgede: https://claude.ai/artifact/BpKc37u6NwnTkE7ZHUiPNi

## Uygun satıcı

- Shopify kullanıyor, ürünlerinde SKU yazıyor.
- En az bir tedarikçiden düzenli fiyat listesi alıyor ve eski listeyi saklıyor.
- Tedarikçinin ürün kodu mağazadaki SKU ile aynı. Değilse v0.2 eşleştiremez.
- Sonucu bizimle kontrol etmeye zaman ayırabiliyor.

## İlk mesaj

> Merhaba, tedarikçi fiyatı değiştiğinde hangi ürünlerin marjının düştüğünü gösteren bir araç geliştiriyoruz. İlk denemeyi birkaç Shopify satıcısıyla yapmak istiyoruz. Araç kendi bilgisayarınızda çalışıyor, mağazanıza bağlanmıyor. İlgilenirseniz kısa rehberi gönderebilirim.

## Uydurma veriyle gösterim

En kolayı pencere: README'deki gibi açın ve examples/shopify klasöründen şu dosyaları seçin.

| Alan | Dosya | Tarih |
|---|---|---|
| Mağaza ürünleri | store_export_multi_supplier.csv | |
| Önceki tedarikçi listesi | supplier_previous_excel.csv | 01.11.2026 |
| Güncel tedarikçi listesi | supplier_current_excel.csv | 01.12.2026 |
| Sütun eşleme dosyası | mapping_excel.csv | |

"Mağazada başka tedarikçilerin ürünleri de var" kutusunu işaretleyin. Aşağıdaki 1-3. adımlardaki dosya adları, kaydederken seçtiğiniz ada göre değişir.

Komutla göstermek isterseniz SupplierGuard klasöründe tek satır olarak çalıştırın. Windows'ta python3 yerine py -3 yazın.

~~~sh
python3 -m supplierguard --store examples/shopify/store_export_multi_supplier.csv --previous examples/shopify/supplier_previous_excel.csv --current examples/shopify/supplier_current_excel.csv --mapping examples/shopify/mapping_excel.csv --previous-date 2026-11-01 --current-date 2026-12-01 --unlisted-output report-unlisted.csv --output-format excel-tr --output report-demo.csv
~~~

1. report-demo.csv dosyasını açın. 6 üründen 5'i uyarılı.
2. KUPA-001 ile KUPA-002'yi karşılaştırın. Zam aynı, ama kampanyadaki ürünün marjı %17,50, diğerininki %34,00.
3. report-unlisted.csv dosyasında başka tedarikçinin iki ürününü gösterin.
4. İki tarihin yerini değiştirip yeniden çalıştırın. Araç durur ve rapor değişmez.

## Gerçek deneme

1. Satıcıdan yalnız sütun adlarını ve docs/V02-HAZIRLIK.md'deki yanıtları alın.
2. Eşleme dosyasını hazırlayın. Gerçek sütun adları gizli bilgi içermiyorsa uydurma satırlarla bir örnek ekleyip test edin.
3. Aracı satıcının bilgisayarında birlikte çalıştırın. Gerçek dosyaları almayın, depoya koymayın.
4. 100 varyantı satıcının kendi hesabıyla karşılaştırın. Yanlış eşleşme hedefi sıfır.
5. Şunları kaydedin: karşılaştırılan varyant sayısı, yanlış eşleşme, yanlış veya eksik uyarı, karşılaşılan hata kodları, kontrolün eskiden ve şimdi kaç dakika sürdüğü.
6. docs/EKIP.md'deki pilot sorularını sorun. Ücretlendirme ve satış kararı pilot sonrasındadır; söz vermeyin.
