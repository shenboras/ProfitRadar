# Nexvora ProfitRadar · Portföy projesi

ProfitRadar, Shopify siparişlerini ürün maliyetleri ve sipariş giderleriyle birleştirerek **hangi SKU’nun katkısının düştüğünü ve nedenini** gösteren yerel bir e-ticaret pilotu. Katkı, vergi hariç sipariş gelirinden ürün maliyeti ve değişken giderler çıkarılarak hesaplanır.

## 90 saniyelik demo

Python 3.14 ile `ProfitRadar` klasöründen çalıştırın. Demo ek paket ve Shopify hesabı gerektirmez. Tarayıcıda iki dönem karşılaştırması açılır. Örnek siparişler geçici bir SQLite veritabanında saklanır.

```sh
python3.14 -m tools.portfolio_demo
```

1. **Dönem karşılaştırması.** Örnek katkı ilk dönemde **390 TL**, ikinci dönemde **180 TL**. Fark **−210 TL**.
2. **SKU uyarısı.** `MUG` satış adedi 2’den 1’e düşüyor. Adet etkisi **−195 TL**, gider etkisi **−15 TL**. İki etki toplam farkla eşleşiyor.
3. **Eksik veri ve takip.** İlk dönemin özet dışı siparişlerinde `BAG` için eksik maliyeti görün. `MUG` uyarısını okundu veya çözüldü olarak işaretleyin, ardından durumun korunduğunu görmek için sayfayı yenileyin. Aynı anonim örnek CSV’yi tekrar yüklediğinizde **0 yeni sipariş** görünür.

[Tam ekran görüntüsü](docs/images/portfolio-shopify-alert.png) · [Örnek Shopify CSV’si](tests/fixtures/shopify_seller_orders_anonymous.csv) · [Pilot kullanım kılavuzu](docs/SHOPIFY_PILOT.md)

## Teknik yaklaşım ve doğrulama

- **Finans motoru.** Parasal hesapları kesin aritmetik ve açık para birimiyle yürütür. SKU maliyetini sipariş tarihine göre seçer. Gerekli girdileri eksik siparişler katkı toplamının dışında kalır.
- **Yerel pilot.** Python, SQLite ve yerel HTML/JavaScript tarayıcı arayüzü kullanır. Anonim CSV aktarımı ve uyarı geçmişi otomatik testlerle doğrulanır. Ayrı Tkinter masaüstü arayüzü Türkçe, İngilizce ve Bulgarca sunulur.
- **Shopify test mağazası.** Pilot oturumlarında sipariş aktarımı ilk seferde 1, tekrarda 0 yeni sipariş üretti. BulkEditor’da açık onaylı fiyat değişikliği, geri alma ve yarım kalan toplu işleme devam denendi. Aynı onayın tekrarında 0 yazım görüldü.

**Durum.** Tek geliştiricili yerel portföy pilotu. Gerçek satıcı CSV’siyle kabul testi, müşteri doğrulaması ve ücretli SaaS yayını tamamlanmadı. Demo verileri sentetiktir.

## Sürüm ve eski dağıtım bilgileri

Tek mağazanın sipariş katkısını yerel olarak hesaplar. Python 3.14 ile test edildi. Temel raporlar ek paket gerektirmez. Excel ve PDF için aşağıdaki isteğe bağlı paketleri kullanın. Rapor üretimi çevrimdışıdır.

## Standart ve Pro · Önceki dağıtım

[Planlar, fiyatlandırma, lisans düzenleme ve yedekleme](PLANS.md). Standart CSV, Shopify sipariş katkısı ve SKU maliyetleri ücretsizdir. Ürün katkısı, reklam, mutabakat ve Excel/PDF örnek komutları etkin Pro gerektirir. Sabit örneklerle pilot provası herkese açıktır.

## Yayın durumu

1.0.0 yerel derlemesi test edildi. Ticari dağıtım için [yayın kılavuzundaki](RELEASE.md) gerekli onaylar bekleniyor. [RC1 arşivi](dist/1.0.0-rc1/ProfitRadar-1.0.0-rc1-macOS-arm64.zip) geri dönüş için korunmuştur. Yerel ZIP'ler Git'e dahil edilmez.

## macOS uygulaması

Apple Silicon için [yerel macOS paketi](dist/1.0.0/3/ProfitRadar-1.0.0-b3-local-macOS-arm64.zip) Python çalışma zamanını içerir. [Kurulum, paket kontrolleri ve yayın durumu](RELEASE.md) belgesini inceleyin. Bu pakette ticari yayıncı anahtarı ve Apple noter onayı yoktur.

Masaüstünde **Yardım** düğmesi kullanım özeti, sürüm ve lisans durumunu seçilen dilde gösterir. Kaynak koddan sürümü görmek için `.venv/bin/python -m profitradar --version` çalıştırın. Aşağıdaki geliştirme komutları kaynak proje içindir.

## Pilot doğrulaması (v0.9)

Altı raporu örnek veriler ve sabit kontrol toplamlarıyla sınamak için ProfitRadar klasöründe çalıştırın.

```sh
.venv/bin/python -m profitradar.pilot --demo
```

Pro ile masaüstünde raporu oluşturun ve üst çubuktan **Mutabakat** seçin. Standart CSV ve standart reklam örnekleri için [standart kontrol](examples/control_standard.csv), diğer dört örnek için [Shopify kontrol](examples/control_shopify.csv) dosyasını kullanın. Bu işlem ekranda seçili para birimi dahil mevcut raporun bütün para birimlerini karşılaştırır.

[Katılımcı görevleri, gerçek veri komutları ve kabul ölçütleri](pilot/README.md) ile [oturum formu](pilot/oturum.md) pilot klasöründedir. Gerçek mağaza kontrollerini bağımsız verilerle, proje dışında çalıştırın. Sentetik prova gerçek kullanıcı onayı yerine geçmez.

## Güvenlik ve performans (v0.8)

Mevcut CLI komutları ve masaüstü raporları aynı şekilde çalışır. Dosya seçerken normal yerel dosyaları kullanın. CSV girişlerine aşağıdaki sınırlar uygulanır. Sınırı aşan dosyalardan kısmi sonuç üretilmez.

| Kontrol | Üst sınır |
| --- | ---: |
| Açılışta dosya boyutu | 128 MiB |
| Dosya başına veri kaydı (başlık hariç) | 250.000 |
| Kayıt başına sütun | 512 |
| Çok satırlı CSV kaydı, satır sonları dahil | 262.144 karakter |
| Sipariş kimliği, SKU, kanal ve kampanya alanlarının her biri | 256 karakter |
| Parasal girdi | 32 karakter |
| Shopify ürün adedi | 12 basamak |

Python CSV okuyucusunun tek alan sınırı da geçerlidir. Boyut sınırları sistemin kullanılabilir belleğini garanti etmez. Özellikle büyük PDF ve Excel çıktıları bellekte hazırlanır. Daha küçük dosyalara ayırırken bir siparişin tüm satırlarını ve ilgili giderlerini birlikte tutun. Aynı para biriminin katkı oranlarını birleştirirken toplam katkıyı toplam net satışa bölün.

- Adlandırılmış sütunları kullanan okuyucular yalnızca gerekli alanları işlemeye aktarır. Standart CSV başlık sırası değişmedi.
- Yayıncı açık anahtarı ve lisans sınırlı okunur. Yerel lisans, doğrulama tamamlandıktan sonra geçici dosyadan değiştirilir. Özel anahtar yönetimi ve önceki çevrimdışı lisans sınırlamaları değişmedi.
- Excel ve PDF hedefleri yazım başlamadan kontrol edilir. Hedefin kendisi sembolik bağlantı, klasör veya özel dosyaysa üzerine yazılmaz. İki biçim birlikte istendiğinde iki çıktı da önce hazırlanır. Son kayıtlar ayrı işlemlerdir. İkinci dosyanın son kaydı başarısız olursa birinci dosya kaydedilmiş olabilir.
- Masaüstünde kaydetme arka planda yapılır. İşlem sürerken ikinci bir kayıt başlatılamaz. Dil değişirse dosya, kayıt başlatılırken seçili dilde kalır. Başarı veya hata bildirimi gelene kadar uygulamayı açık tutun.
- Bu kontroller bağımsız güvenlik denetimi, kötü amaçlı yazılım taraması veya uygulama bütünlüğü koruması sağlamaz.

### Ölçümleri tekrarlama

ProfitRadar klasöründe aşağıdaki komutları çalıştırın. Excel ölçümü openpyxl gerektirir.

```sh
.venv/bin/python -m tools.benchmark
.venv/bin/python -m tools.benchmark --excel
.venv/bin/python -m unittest discover -v
.venv/bin/python -m unittest tests.desktop -v
```

| Aynı makinede sentetik veri | v0.7 | v0.8 |
| --- | ---: | ---: |
| Standart CSV, 30.000 sipariş | 248,3 ms | 161,2 ms |
| Reklam özeti, 30.000 sipariş | 280,0 ms | 184,1 ms |
| Her iki raporda izlenen tepe bellek | 14,94 MiB | 13,57 MiB |
| Excel yazımı, 3.000 ayrıntı satırı | 881,0 ms | 554,4 ms |

İlk iki süre beş çalıştırmanın ortancasıdır. CSV okuma ve hesaplama dahildir. Örnek veri üretimi, uygulama başlangıcı ve ekran çizimi dahil değildir. Reklam ölçümü kampanya eşleştirmesi içermez. Bellek ayrı çalıştırmada tracemalloc ile izlenen Python tahsisleridir, tüm süreç belleği değildir. Excel süresi üç yazımın ortancasıdır. Dosya tekrar açılarak satır sayısı kontrol edilir. Sonuçlar donanıma ve veri dağılımına bağlıdır.

## Çevrimdışı lisanslama (v0.7)

Standart süresiz ücretsizdir. Ürün katkısı, reklam analizleri, mutabakat ve Excel/PDF için aktif Pro gerekir. Pro, çıktıların not alanına imzalı lisans sahibinin adını ekleyebilir. Bu tercih varsayılan olarak kapalıdır. Lisans dosyasının imzası Excel veya PDF belgesine dijital imza eklemez.

Lisans işlemleri için proje ortamına `.venv/bin/python -m pip install -r requirements-license.txt` ile cryptography kurulur. Excel ve PDF için aşağıdaki dışa aktarma paketleri de gerekir. Rapor hesaplamaları bu paketler olmadan çalışır.

### Kullanıcı işlemleri

Uygulamayı `.venv/bin/python -m profitradar.gui` ile açın. Üst çubuktan **Lisans** seçin. **Etkinleştir / Yenile** ile yayıncının verdiği .prlic dosyasını seçin. Pro etkinse **Rapora lisans sahibini ekle** seçeneğini açıp lisans penceresini kapatın. Bu seçenek oturumla sınırlıdır, yenileme ve kaldırma sonrasında kapanır. Adı içeren raporları paylaşmadan önce kontrol edin.

```sh
.venv/bin/python -m profitradar.license_cli status
.venv/bin/python -m profitradar.license_cli activate ~/Downloads/customer.prlic
.venv/bin/python -m profitradar.license_cli --lang en status
.venv/bin/python -m profitradar examples/orders.csv --branded --xlsx named.xlsx --pdf named.pdf
```

Etkinleştirme ve yenileme aynı komutu kullanır. Geçersiz, süresi dolmuş veya henüz başlamamış dosya mevcut kaydı değiştirmez. Başlangıç ve bitiş tarihleri UTC takvimine göre dahildir. Durum komutu Standart veya etkin Pro için 0, hatalı veya süresi geçersiz kayıt için 1 döndürür. Pro gerektiren kayıt işlemi yetki yoksa dosya üretmez.

**Yerel lisansı kaldır** veya `.venv/bin/python -m profitradar.license_cli remove` yalnızca bu kullanıcının `~/.nexvora/profitradar/license.prlic` kopyasını siler. Orijinali ayrı saklayın. Bu işlem başka bilgisayarlardaki lisansları iptal etmez.

### Yayıncı için ilk kurulum

Bu kaynak ağacına ticari anahtar dahil edilmemiştir. Pro etkinleştirmesi için dağıtımdan önce yayıncı açık anahtarı yerleştirilmelidir. Aşağıdaki komutları yalnızca yayıncının kontrolündeki makinede proje klasöründen çalıştırın. İlk iki komut tek seferliktir. Yeni müşteri veya yenileme için mevcut anahtarla yalnızca issue komutunu kullanın.

```sh
.venv/bin/python -m tools.issuer init --key "$HOME/profitradar-issuer.pem"
.venv/bin/python -m tools.issuer public --key "$HOME/profitradar-issuer.pem" --out profitradar/issuer.pub
.venv/bin/python -m tools.issuer issue --key "$HOME/profitradar-issuer.pem" --owner "Demo Store" --start "$(date -u +%F)" --plan trial --customer DEMO-001 --reference TRIAL-001 --paid-eur 0 --out "$HOME/demo.prlic"
```

Örnek tarihleri ve adı gerçek sözleşmeye göre değiştirin. Araç parolayı terminalde sorar ve mevcut dosyaların üzerine yazmaz. Parolalı özel anahtarı ve parolayı ayrı güvenli yerlerde yedekleyin. Özel anahtar ve yönetici araçları müşteri paketine girmez. Uygulamaya yalnızca `profitradar/issuer.pub` eklenir. Müşteriye kendi .prlic dosyasını verin. Açık anahtarın değiştirilmesi önceki anahtarla imzalanan lisansları geçersiz kılar.

Lisans içeriği gizli değildir. Ürün, biçim sürümü, plan, isim ve geçerlilik tarihleri imzalanır. [Ed25519 doğrulaması](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) için cryptography kullanılır. Bu sürüm yerel saate ve dağıtılan uygulamanın bütünlüğüne dayanır. Cihaz sınırı, saat geri alma koruması, uzaktan iptal, ödeme ve sunucu bağlantısı yoktur.

## Excel ve PDF dışa aktarma (v0.6)

Bu Mac’te hazırlanan proje ortamıyla uygulamayı ProfitRadar klasöründe açın.

```sh
.venv/bin/python -m profitradar.gui
```

Yeni bir kurulumda önce Python 3.14 ile sanal ortamı oluşturun. Paket indirmek için internet erişimi gerekir.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-export.txt
```

Excel için openpyxl, PDF için ReportLab kullanılır. PDF için macOS'ta Arial, Linux'ta DejaVu Sans veya Windows'ta Arial gerekir. Tkinter masaüstü ekranında kullanılır.

1. Altı rapor türünden birini seçin ve raporu oluşturun.
2. Sağ üstten dosyanın dilini seçin. Sonuçlar bölümündeki **Excel** veya **PDF** düğmesine basın.
3. Dosya adını ve konumunu seçin. Ekranda tek para birimi seçili olsa da kaydedilen dosya tüm para birimlerini kapsar.

Komut satırında önceki rapor komutlarına `--xlsx` ve/veya `--pdf` ekleyin.

```sh
.venv/bin/python -m profitradar examples/orders.csv --xlsx orders.xlsx --pdf orders.pdf
.venv/bin/python -m profitradar examples/products.csv --sku-costs examples/sku_costs.csv --expenses examples/expenses.csv --products --export-lang bg --pdf products.pdf
.venv/bin/python -m profitradar examples/orders.csv --ads --campaigns examples/campaigns.csv --export-lang en --xlsx campaigns.xlsx
```

- Dosya dili varsayılan olarak Türkçedir. `--export-lang tr`, `en` veya `bg` yalnızca dosyalara uygulanır. Terminal çıktısı Türkçe kalır.
- CLI mevcut dosyaları korur. Bilerek değiştirmek için `--overwrite` ekleyin. Girdi dosyaları hedef olarak kullanılamaz. Masaüstünde mevcut dosya için sistemin kaydetme onayı kullanılır.
- Excel çalışma kitabı, her para birimi için ayrı sayfada sabit bir rapor içerir. Tutar ve oranlar sayısaldır. Sayıların gösterimi Excel’in bölge ayarlarına bağlıdır. Kimlikler metin olarak yazılır. Kaynak CSV değişirse raporu tekrar oluşturun.
- PDF yatay A4 kullanır. Her para birimi yeni sayfada başlar. Devam sayfalarında tablo başlıkları tekrarlanır.
- Ürün katkılarının tahmini olduğu ve reklam harcamalarının kapsamı dosyalarda belirtilir. Sipariş raporları kimlik ve tarih içerir. Dosyaları paylaşırken bunu dikkate alın.

Ortak rapor modeli `document.py`, biçime özel yazıcılar `excel.py` ve `pdf.py`, geçici dosya ve kayıt yönetimi `export.py` içindedir. Test bağımlılıkları ve tüm kontroller için aşağıdaki komutları kullanın. Son komut grafik oturumu gerektirir.

```sh
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m unittest discover -v
.venv/bin/python -m unittest tests.desktop -v
```

## Masaüstü arayüzü

Python 3.14 ve Tkinter ile ProfitRadar klasöründe çalıştırın.

```sh
python3 -m profitradar.gui
```

1. Sağ üstten Türkçe, English veya Български seçin. Başlangıç dili Türkçedir. İngilizce için `python3 -m profitradar.gui --lang en`, Bulgarca için `python3 -m profitradar.gui --lang bg` kullanabilirsiniz.
2. Soldan rapor türünü seçin. **Örnek yükle** seçili raporun örnek dosyalarını açar ve hesaplamayı başlatır.
3. Kendi verileriniz için her alanda **CSV seç** düğmesini kullanın. Tüm dosyalar seçilince **Rapor oluştur** etkinleşir.
4. Katkı raporunda sağ üstteki para birimi listesinden sonuçları ayrı ayrı inceleyin. Ayrıntılar alanında zararlı ve başabaş siparişleri görebilirsiniz.

| Rapor | Gerekli dosyalar |
| --- | --- |
| Standart CSV | Siparişler |
| Shopify · Ürün maliyeti | Shopify siparişleri ve SKU maliyetleri |
| Shopify · Katkı | Shopify siparişleri, SKU maliyetleri ve giderler |
| Shopify · Ürün katkısı | Lineitem price içeren Shopify siparişleri, SKU maliyetleri ve giderler |
| Reklam · Standart CSV | Siparişler ve isteğe bağlı kampanya eşleştirmesi |
| Reklam · Shopify | Shopify siparişleri, SKU maliyetleri, giderler ve isteğe bağlı kampanya eşleştirmesi |

Dil değişimi seçili dosyaları, para birimini ve sonucu korur. Dosya değişimi eski sonucu siler. Rapor türünü değiştirmek dosya seçimini de sıfırlar. Oturum kapanınca dil ve dosya seçimleri kaydedilmez. Arayüz dili CSV başlıklarını veya dosyada kullanılan ondalık noktayı değiştirmez. Sistem dosya penceresinin dili işletim sistemine bağlıdır.

`profitradar/gui.py` Tkinter ekranını ve arka planda dosya okumayı yönetir. `reports.py` masaüstü ile komut satırının ortak rapor akışını, `i18n.py` metin ve hata çevirilerini içerir. Hesaplamalar yereldir.

Grafik oturumunda gerçek pencere testleri için `python3 -m unittest tests.desktop -v` çalıştırın. Bu testler kısa süreli pencereler açar ve ekran gerektirmeyen testlerden ayrı çalışır.

## Komut satırı (Türkçe)

ProfitRadar klasöründe örnek raporu oluşturun ve testleri çalıştırın.

```sh
python3 -m profitradar examples/orders.csv
python3 -m unittest discover -v
```

Kendi dosyanız için örnek yolunu değiştirin. Gerçek müşteri verilerini proje dışında tutun.

```sh
python3 -m profitradar "$HOME/Downloads/orders.csv"
```

Başarıda rapor standart çıktıya yazılır ve çıkış kodu 0 olur. Okuma veya doğrulama hatasında program ilk hatayı standart hata akışına yazar ve kod 1 ile çıkar. Kısmi rapor oluşturmaz. Komut argümanı hatasında çıkış kodu 2 olur.

## Standart CSV hazırlama (v0.1 uyumlu)

[Örnek dosyayı](examples/orders.csv) şablon olarak kullanın. UTF-8 (BOM isteğe bağlı), virgül ayırıcı ve aşağıdaki başlık sırası zorunludur. Her siparişi bir kez yazın.

```csv
order_id,date,currency,sales,shipping_income,refund,product_cost,shipping_cost,fees,ads,other_cost
A-1001,2026-12-01,EUR,100,5,0,45,8,3,15,0
```

| Alan | Anlamı |
| --- | --- |
| order_id | Dosya genelinde benzersiz sipariş kimliği |
| date | Geçerli takvim tarihi, YYYY-MM-DD |
| currency | Büyük harfli para birimi kodu |
| sales | İndirim sonrası, iade öncesi satış. Satış vergisi ve kargo hariç |
| shipping_income | Müşteriden alınan kargo bedeli |
| refund | Satışla aynı vergi bazında pozitif iade tutarı. İade yoksa 0 |
| product_cost | Geri kazanılan stok düşüldükten sonra toplam ürün maliyeti |
| shipping_cost | Satıcının kargo gideri |
| fees | Komisyon ve işlem ücretleri |
| ads | Yalnızca bu siparişe ayrılan reklam gideri |
| other_cost | Diğer değişken giderler |

Tutarlar negatif olamaz. Boş alan bırakmayın. Gider yoksa 0 yazın. Ondalık için nokta kullanın (örneğin 12.50). Binlik ayırıcı ve para simgesi kullanmayın. İade, satış ve kargo geliri toplamını aşamaz.

| En fazla ondalık basamak | Desteklenen kodlar |
| --- | --- |
| 0 | JPY KRW |
| 2 | EUR TRY USD GBP BGN CHF CAD AUD NZD PLN SEK NOK DKK CZK HUF RON CNY INR AED SAR BRL MXN |
| 3 | KWD BHD |

Liste dışındaki kodlar reddedilir. Kur dönüşümü yapılmaz.

## Raporu yorumlama

- Net satış = satış + kargo geliri − iade.
- Değişken gider = ürün maliyeti + kargo gideri + ücretler + reklam + diğer giderler.
- Katkı = net satış − değişken gider. Sabit gider ve gelir vergisi kapsam dışıdır.
- Katkı oranı = 100 × toplam katkı / toplam net satış. Toplam net satış sıfırsa oran tanımsızdır. Yalnızca gösterimde iki basamağa yuvarlanır. Tam yarıda en yakın çift basamak seçilir.

Örnek altı siparişin net satışı 425,00 EUR, değişken gideri 358,00 EUR ve katkısı 67,00 EUR olur. Katkı oranı %15,76 çıkar. A-1002 ve A-1004 toplam −20,00 EUR katkıyla bu toplama dahildir. A-1006 başabaştır.

## Kod düzeni

- `profitradar/reader.py` dosyayı doğrular ve tutarları en küçük para birimine dönüştürür.
- `profitradar/engine.py` doğrulanmış siparişleri tam sayılar ve kesirlerle hesaplar. Dosya okumaz.
- `profitradar/__main__.py` komut satırını, biçimlendirmeyi ve çıkış kodlarını yönetir.
- `tests/` hesaplama, CSV doğrulama ve gerçek komut satırı süreçlerini sınar.

## Shopify siparişlerini içe aktarma (v0.2)

[Shopify sipariş dışa aktarma belgesi](https://help.shopify.com/en/manual/fulfillment/managing-orders/exporting-orders) üzerinden sipariş CSV biçimini inceleyebilirsiniz. İşlem geçmişi CSV'si desteklenmez. Tek mağazadan rapora dahil etmek istediğiniz siparişleri seçin. İptal ve ödeme durumları otomatik filtrelenmez.

### 1.2 dosya sözleşmesi

Tarihsel fiyat için aşağıdaki gibi dört sütun kullanın.

```csv
sku,currency,unit_cost,valid_from
MUG,EUR,12.50,2026-01-01
MUG,EUR,14.00,2026-12-02
```

Siparişin CSV’deki takvim gününde başlayan veya daha önce başlamış en son maliyet geçerlidir. Tarihler dahil, dosya sırası serbesttir. Tarihli listede boş tarih, aynı gün için ikinci fiyat veya sipariş tarihinde geçerli fiyat bulunmaması işlemi durdurur. Önceki satırları koruyun. Uygulama dosya geçmişini kendisi saklamaz.

- Shopify verisinde isteğe bağlı sales_basis alanı kullanılıyorsa ilk satırda net_ex_tax beklenir. Kaynak satışın indirim sonrası ve vergi hariç olduğunu dosyayı sağlayan kişi doğrulamalıdır. Matrah dönüşümü yapılmaz.
- Giderlerde refund_tax sütunu isteğe bağlıdır. Örneğin 12 EUR brüt kısmi iade için refund 10 ve refund_tax 2 girin. Toplam Refunded Amount ile aynı olmalıdır. Taxes varsa vergi farkı onu aşamaz. Yalnız tam iadede fark tam olarak Taxes değerine eşitse refund_tax boş kalabilir. İadesiz recovered_cost desteklenmez.
- Shopify kontrol dosyasında product_cost iadeden önceki katalog toplamı, standart CSV’de zaten düzeltilmiş maliyettir. Katkı giderinde geri kazanım yalnız bir kez düşülür. Mutabakat sipariş, satış, gider, katkı, reklam ve ürün maliyeti toplamlarını karşılaştırır. Sadece maliyet raporunda sipariş sayısı ve maliyet kontrol edilir. Tek tek işlemlerin doğruluğunu kanıtlamaz.
- Lineitem id verildiğinde her satırda dolu ve sipariş içinde tekil olmalıdır. Kimlik yokken aynı SKU ve adetle tekrarlanan satırlar açık kimlik gerektirir. Farklı adetli kopyalar bu yöntemle ayırt edilemez.

### 1. Ürün maliyetlerini kontrol edin

```sh
python3 -m profitradar examples/shopify.csv --sku-costs examples/sku_costs.csv
```

- [Sipariş örneği](examples/shopify.csv) gereken İngilizce sütunları gösterir. Name, Created at, Currency, Subtotal, Shipping, Refunded Amount, Lineitem sku ve Lineitem quantity zorunludur. Sütunlar farklı sırada olabilir. Tanınmayan ek sütunlar yok sayılır. Başlıklar benzersiz olmalıdır.
- Her ürün satırında aynı siparişin Name değeri tekrarlanmalıdır. Bir siparişin satırlarını bitişik tutun. İlk satırda tarih (ISO 8601), para birimi ve üç tutar bulunmalıdır. Devam satırlarında üç tutarı boş bırakın. Tarih ve para birimi tekrarlanırsa aynı gün ve para birimi beklenir.
- [Maliyet listesinde](examples/sku_costs.csv) her sku ve currency çifti için tek bir unit_cost girin. Baş ve son boşluklar temizlenir. Büyük/küçük harf ve baştaki sıfırlar önemlidir. Bu üç sütunlu biçim tüm tarihlere uygulanır. Tarihli maliyet seçeneği aşağıdadır.
- Her satırın pozitif tam sayı adedi birim maliyetle çarpılır. Aynı siparişte aynı SKU ve adet tekrarlanıyorsa her kalem için benzersiz Lineitem id gerekir. Eksik eşleşme tüm raporu durdurur.

Örnek sonuçta #101 için 2 × 12,50 + 20,00 = 45,00 EUR bulunur. Bu aşamada geri kazanılan stok henüz düşülmez.

### 2. Katkı raporu alın

```sh
python3 -m profitradar examples/shopify.csv --sku-costs examples/sku_costs.csv --expenses examples/expenses.csv
```

[Gider dosyasında](examples/expenses.csv) her Name için tam bir satır bulunmalıdır. order_id değerine varsa # işaretini de ekleyin. currency siparişle eşleşmelidir. shipping_cost, fees, ads ve other_cost standart CSV ile aynı anlama gelir. Tüm parasal alanları doldurun. Gider veya iade yoksa 0 yazın.

- Subtotal indirim sonrası, iade öncesi ve vergi hariç kabul edilir. Shipping müşteriden alınan vergi hariç kargo geliridir. Discount Amount ve Taxes tekrar düşülmez. Dışa aktarımdaki tutarlar bu tanımlara uymuyorsa önce uyarlayın.
- refund alanına vergi hariç iadeyi girin. Refunded Amount pozitifse refund da pozitif olmalıdır. Shopify tutarı ve satış artı kargo toplamı üst sınırdır. Vergi ayrıştırması otomatik yapılmaz.
- recovered_cost alanına geri kazanılan stokun maliyetini girin. Bu tutar siparişin toplam ürün maliyetinden düşülür ve onu aşamaz.

Örnekte #102 için 24 EUR Shopify iadesinin 20 EUR kısmı vergi hariçtir. 12,50 EUR stok maliyetinin tamamı geri kazanılır. Kalan giderler 7 EUR olduğundan katkı −7 EUR olur. Toplam katkılar EUR için 27,00 ve USD için 10,00 çıkar.

### Modüller

- `tables.py` başlıkları ve satır uzunluklarını denetler, hatalara dosya ve satır bilgisi ekler.
- `costs.py` SKU maliyetlerini ve sipariş giderlerini okur.
- `shopify.py` satırları gruplar ve giderlerle eşleştirerek mevcut hesaplama motoru için siparişler oluşturur.

## SKU bazında tahmini katkı (v0.4)

Masaüstünde **Shopify · Ürün katkısı** seçip **Örnek yükle** düğmesine basın. Üstteki kartlar seçilen para biriminin sipariş toplamlarını gösterir. Alttaki tabloda SKU'lar katkı tutarına göre büyükten küçüğe sıralanır. Eşitlikte SKU sırası kullanılır. Negatif katkılar kırmızı gösterilir.

```sh
python3 -m profitradar examples/products.csv --sku-costs examples/sku_costs.csv --expenses examples/expenses.csv --products
```

[Ürün örneği](examples/products.csv) v0.2 sipariş alanlarına ek olarak her satırda **Lineitem price** ister. Siparişin para biriminde birim fiyat girin. Boş, negatif ve izin verilenden fazla ondalık içeren fiyatlar reddedilir. Sıfır geçerlidir. Eski raporlar bu sütunu gerektirmez. Standart CSV'de SKU ayrıntısı bulunmadığından ürün raporu yalnızca Shopify modunda çalışır.

### Dağıtım yöntemi

1. Her siparişte aynı SKU'nun satırları birleştirilir. Adet, iade edilen ürünler dahil sipariş adedidir.
2. Her satırın ağırlığı birim fiyat × adettir. Fiyatlar yalnızca pay belirler. Net satışın kaynağı yine Subtotal + Shipping − vergi hariç iadedir. Kargo gideri, komisyon, reklam ve diğer giderlerin toplamı da aynı ağırlıklarla dağıtılır.
3. Siparişteki tüm fiyatlar sıfırsa adet payları kullanılır. Aksi halde ücretsiz ürün satış ve ortak gider payı almaz, kendi maliyetini taşır.
4. Ürün maliyeti SKU birim maliyeti × adettir. Geri kazanılan stok tutarı bu maliyetlerin paylarına göre düşülür.
5. Bölünemeyen en küçük para birimleri en büyük kalana göre dağıtılır. Kalanlar eşitse alfabetik SKU sırası kullanılır. Böylece sipariş ve SKU toplamları eşleşir.
6. Her para birimi ve SKU için katkı = toplam net satış − toplam değişken gider. Oran bu toplamlar üzerinden hesaplanır. Net satış sıfırsa oran tanımsızdır.

Örnekte #101 siparişinde MUG ağırlığı 2 × 33 = 66, BAG ağırlığı 44 olur. 105 EUR net satış %60 ve %40 oranında paylaşılır. #102 siparişinin −7 EUR katkısı da MUG toplamına girer.

| Para birimi | SKU | Adet | Net satış | Gider | Katkı | Oran |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| EUR | MUG | 3 | 63,00 | 47,60 | 15,40 | %24,44 |
| EUR | BAG | 1 | 42,00 | 30,40 | 11,60 | %27,62 |
| USD | MUG | 1 | 30,00 | 20,00 | 10,00 | %33,33 |

**Yorumlama sınırı** — Çok ürünlü siparişlerde indirimin, iadenin, geri kazanılan stokun veya ortak giderlerin gerçekte hangi ürüne ait olduğu dosyalardan kesin olarak bilinemez. Özellikle tek bir ürünün iade edildiği siparişlerde tahmini SKU katkısı gerçek dağılımdan sapabilir. Sabit giderler ve gelir vergisi kapsam dışıdır.

Dağıtım ve toplama işlemleri `profitradar/products.py` içinde, dosya okuma ve arayüzden bağımsızdır. Ürün testleri için `python3 -m unittest tests.test_products tests.test_product_report -v` çalıştırın.

## Reklam analizi (v0.5)

Masaüstünde **Reklam · Standart CSV** veya **Reklam · Shopify** seçip **Örnek yükle** düğmesine basın. Kartlar seçilen para birimindeki tüm siparişleri kapsar. Alt bölümde kampanyalar reklam giderine göre azalan sırada görünür. Kampanya dosyasını × düğmesiyle kaldırıp yeniden rapor oluşturabilirsiniz.

```sh
python3 -m profitradar examples/orders.csv --ads
python3 -m profitradar examples/orders.csv --ads --campaigns examples/campaigns.csv
python3 -m profitradar examples/shopify.csv --sku-costs examples/sku_costs.csv --expenses examples/expenses.csv --ads --campaigns examples/shopify_campaigns.csv
```

Standart CSV'de siparişin, Shopify'da gider dosyasının `ads` alanı kullanılır. Bu tutar sipariş katkısında zaten düşülmüştür. Reklam raporu ikinci bir gider eklemez. Shopify reklam analizinde Lineitem price gerekmez.

### Kampanya eşleştirmesi

[Standart örnek](examples/campaigns.csv) ve [Shopify örneği](examples/shopify_campaigns.csv) aynı başlıkları kullanır.

```csv
order_id,channel,campaign
A-1001,Search,Winter
A-1002,Social,Winter
```

Her sipariş en fazla bir kanal ve kampanya çiftine atanır. Shopify için Name değerini # dahil aynen kullanın. Boş alanlar, sipariş dosyasında bulunmayan kimlikler ve mükerrer atamalar raporu durdurur. Aynı kampanya adını kullanan farklı kanallar ayrı hesaplanır. Eşleşmeyen siparişler toplamda kalır ve eşleşme bulunan para birimlerinde ayrı grup olarak gösterilir. Hiç eşleşme yoksa yalnızca genel özet çıkar.

### Metrikler

| Gösterge | Hesap |
| --- | --- |
| Reklam gideri | Siparişlere ayrılan ads toplamı |
| Reklam / Net satış | 100 × reklam gideri / net satış |
| Reklam öncesi katkı | Sipariş katkısı + reklam gideri |
| Katkı | Reklam dahil tüm değişken giderler düşüldükten sonraki tutar |
| Sipariş başına gider (reklam) | Reklam gideri / gruptaki tüm siparişler, iadeler dahil |
| ROAS | Eşleştirilmiş kampanyanın net satışı / kampanyaya ayrılan reklam gideri |
| Başabaş satış / gider çarpanı | Net satış / reklam öncesi katkı |

Net satış kargo geliri ve iadeleri içerir. Sıfır paydada oran tanımsızdır. Başabaş çarpanı yalnızca net satış ve reklam öncesi katkı pozitifken gösterilir. Hesap, mevcut reklam öncesi katkı oranının sabit kalacağını varsayar. Kesirler sunumda yuvarlanır.

Örnekte 425 EUR net satışın 79 EUR tutarı reklam gideridir. Reklam öncesi 146 EUR katkıdan 67 EUR kalır. Search / Winter 50 EUR harcamayla 325 EUR net satış ve 87 EUR katkı sağlar. Social / Winter için 55 / 17 = 3,24× ROAS görülür. Bu grubun reklam öncesi katkısı zaten −3 EUR olduğundan reklamla birlikte katkı −20 EUR olur. Eşleştirilmemiş 12 EUR harcama genel toplama dahildir.

**Kapsam sınırı** — Yalnızca siparişlere dağıtılmış harcamalar ölçülür. Satış getirmeyen reklamların dağıtılmamış maliyeti ve reklam platformlarındaki toplam bütçe içe aktarılmaz. Bu nedenle ROAS platform raporundan farklı olabilir. Kampanya eşleştirmesi kullanıcı beyanına dayanır. Reklamın satışa etkisini tek başına kanıtlamaz.

`profitradar/ads.py` hesaplamaları, `profitradar/campaigns.py` eşleştirme doğrulamasını yürütür. İlgili testleri çalıştırmak için `python3 -m unittest tests.test_ads tests.test_campaigns tests.test_ads_cli -v` kullanın.

### Aurora Elite 1.3 kaynak eşleşmesi

AuroraDesktop ayrı bir kaynak klasörüdür. Bu klasörde `shasum -a 256 -c "$PROFITRADAR/aurora-1.3.sha256"` ile pilot kaynaklarının sürüm eşleşmesini denetleyin. PROFITRADAR, çekirdeğin kök yoludur. Her iki Aurora derleyicisi core.sha256 ile motoru denetler. Motor değiştiğinde testlerden sonra ProfitRadar kökünden `shasum -a 256 profitradar/*.py` çıktısıyla bu listeyi güncelleyin. Aurora kaynakları değişirse sürüm listesini de yenileyin. Özet listesi kaynakların yedeği değildir.

## Kayıp Radarı · Aurora Pro 1.3

1. Aurora’da Pro lisansıyla **Kayıp Radarı** sekmesini açın. Nexvora Store örneğinde 30 günü seçin. 44 zararlı sipariş, −638,04 EUR negatif katkı ve −2,05 yüzde puan oran değişimi beklenir. 90 günlük örnekte 122 zararlı siparişin katkısı −2.165,28 EUR. Önceki 90 günlük veri bulunmuyor.
2. En büyük kaybı açın. Her sipariş bir kez sayılır. Sıralama iade ve gider tutarlarına dayanır. Bir kalemin sıfırlanması diğer tutarlar sabitken başabaşa yetebilir. Bu hesap neden kanıtı veya tasarruf taahhüdü sağlamaz.
3. Pencereler son sipariş gününden geriye doğru bitişik 7, 30 veya 90 takvim günüdür. Önceki dönem başlangıcına kadar uzanan kayıt ve önceki dönemde sipariş gerekir. Eksik günler otomatik doğrulanmaz. Net satış sıfırsa oran farkı gösterilmez. Oran değişimi toplam katkı / toplam net satış üzerinden hesaplanır.
4. İki dönemdeki ortak SKU’ların adet ağırlıklı brüt katalog maliyeti karşılaştırılır. Etki, yuvarlanmamış birim maliyet farkı × güncel adettir. Geri kazanım öncesi tutardır. Zarar toplamına eklenmez. Shopify kalem fiyatları ve tarihsel katalog gerekir. Sabit katalog geçmiş değişimi gösteremez.
5. Kendi CSV dosyalarınızı yüklediğinizde benzersiz bir mağaza kodu girin. **Referansı yönet → Kaydet / üzerine yaz** seçeneğini kullanın. Düzeltilmiş dosyaları yükleyip aynı kod, kaynak türü ve dönem uzunluğuyla **Karşılaştır** seçin. Her kombinasyonda tek referans tutulur. Kimliği ve tarihi eşleşen siparişin katkısı sıfıra veya üstüne çıktıysa zarardan çıkmış sayılır. İlk kez görülenler ve eşleşmeyenler ayrıca belirtilir. Otomatik mağaza doğrulaması yoktur.
6. Kayıt isteğe bağlıdır. Yerel ~/.nexvora/profitradar/leaks klasöründe sipariş kimliği özeti, gün, zarar tutarı ve tarih aralığı tutulur. Dosya şifreli değildir. Özetleme anonimlik garantisi vermez. **Referansı sil** ile ilgili kaydı kaldırın. Örnek mağazada kayıt düğmeleri gösterilmez.

Uyarılar rapor yüklemesinde hesaplanır. Arka planda izleme, bildirim gönderimi ve ayrı radar Excel/PDF çıktısı bulunmaz. Tkinter ve CLI raporları mevcut kapsamını korur.
