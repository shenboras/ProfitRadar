# Nexvora · SupplierGuard

Müstecep ProfitRadar üzerinde çalışıyor. Sen SupplierGuard’ın geliştirme sorumlususun. İki araç ayrı çalışacak. Hedefimiz e-ticaret ve dropshipping yapan bir satıcının şu sorusunu yanıtlamak.

**Tedarikçi fiyatını değiştirdiğinde hangi ürünlerimin marjı tehlikeye giriyor?**

Bu klasörde geliştirme talimatları, sentetik veriler ve bağımsız kabul kontrolü var. Uygulamayı Codex ile burada yazacaksın. Henüz çalışan bir ürün yok.

## İlk gün

1. ZIP'i bilgisayarına çıkar. Codex'te doğrudan AGENTS.md dosyasını içeren SupplierGuard klasörünü aç. ProfitRadar klasörünü kullanma.
2. Terminalde aşağıdaki ilk komutla Python sürümünü kontrol et. Python 3.11 veya üzeri kullan. Windows'ta py yoksa python komutunu dene. Python eksikse https://www.python.org/downloads/ adresinden kur.
3. ILK-MESAJ.txt içeriğini yeni Codex sohbetine yapıştır. Codex'in doğru klasörü ve kapsamı okuduğunu kontrol et. Geliştirme için standart kütüphane yeterli.
4. Kod hazır olunca aynı klasörde kalan komutları çalıştır. Önce örnek raporu aç, ardından test çıktılarını kontrol et. Git kullanıyorsan ayrı bir özel depo aç. İlk değişiklikten önce bu paketi başlangıç sürümü olarak kaydet.

### Windows PowerShell

~~~powershell
py -3 --version
py -3 -m supplierguard --store samples/store.csv --previous samples/previous.csv --current samples/current.csv --output report.csv
py -3 -m unittest discover -s tests -v
py -3 tests/acceptance.py
~~~

### macOS veya Linux

~~~sh
python3 --version
python3 -m supplierguard --store samples/store.csv --previous samples/previous.csv --current samples/current.csv --output report.csv
python3 -m unittest discover -s tests -v
python3 tests/acceptance.py
~~~

### Pencereyle kullanım

Windows'ta SupplierGuard.pyw, macOS'ta SupplierGuard.command dosyasına çift tıklayın. Dosyaları seçip Rapor oluştur düğmesine basın. Denemek için examples/shopify klasöründeki uydurma dosyaları kullanabilirsiniz. Ayrıntılar docs/ARAYUZ.md dosyasında.

### Tarih ve eşik seçenekleri (v0.2, isteğe bağlı)

Aynı komutun sonuna eklenir. Kurallar docs/V02.md dosyasında.

~~~sh
--previous-date 2026-11-01 --current-date 2026-12-01 --cost-up-pct 7.5 --low-margin-pct 25
~~~

Tarihler dosyaların yer değiştirmesini yakalar. Eşik verilmezse %5 ve %20 kullanılır.

### Raporu Türkçe Excel'de açmak (v0.2, isteğe bağlı)

Komutun sonuna `--output-format excel-tr` ekleyin. Rapor noktalı virgül ve virgüllü ondalıkla yazılır. Excel, 0042 gibi kodları 42 olarak gösterebilir; dosyadaki değer doğrudur.

### Shopify dosyasıyla kullanım (v0.2)

Sütunların anlamı bir eşleme dosyasında yazılır. Uydurma örnek dosyalar examples/shopify klasöründe. Tek satır olarak çalıştırın; Windows'ta python3 yerine py -3 yazın.

~~~sh
python3 -m supplierguard --store examples/shopify/store_export.csv --previous examples/shopify/supplier_previous.csv --current examples/shopify/supplier_current.csv --mapping examples/shopify/mapping.csv --previous-date 2026-11-01 --current-date 2026-12-01 --output report-shopify.csv
~~~

Mağazada başka tedarikçilerin ürünleri de varsa komutun sonuna `--unlisted-output report-unlisted.csv` ekleyin. Tedarikçi listelerinde hiç geçmeyen ürünler rapora alınmaz, bu dosyada listelenir. Örnek mağaza dosyası examples/shopify/store_export_multi_supplier.csv.

Tedarikçi dosyası Türkçe Excel'den geliyorsa (noktalı virgül ve 12,50 gibi fiyatlar) eşlemeye şu iki satırı ekleyin ve dosyayı "CSV UTF-8" türüyle kaydedin. Örnekler examples/shopify klasöründeki _excel ile biten dosyalarda.

~~~csv
supplier,delimiter,,semicolon
supplier,decimal_separator,,comma
~~~

Excel, 0042 gibi kodların başındaki sıfırları silebilir. Dosyayı kaydetmeden önce kod sütununu Metin biçimine alın.

Kendi dosyanız için mapping.csv dosyasını kopyalayıp sütun adlarını ve sabit değerleri değiştirin.

## Teslim

Beklenen raporda 100 satır var. 80 satır en az bir uyarı taşıyor. İlk ürünün maliyeti 60'tan 66'ya çıkıyor. Kampanya fiyatı 80 olduğundan yeni marj %17,50. İki uyarı da görünmeli. Bu bir sentetik doğrulama seti. Gerçek mağaza pilotu ayrıca yapılacak.

Müstecep'e sürümü, değişen dosyaları, test sayısını, kabul kontrolü çıktısını, sentetik raporu ve açık sorunları gönder. Özel depo kullanıyorsanız commit kimliğini de paylaş. Müşteri verisi, API anahtarı veya parola gönderme. Ortak CSV alanlarını değiştirmeden önce birlikte karar verin.
