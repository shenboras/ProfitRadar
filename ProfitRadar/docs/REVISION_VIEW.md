# Rapor revizyon geçmişi

Yerel Commerce pilotunda tarayıcıda revizyon seçebileceğiniz tek bir HTML dosyası oluşturun.

```sh
python -m profitradar.revision_view pilot.sqlite alice tenant-a shop batch-1 revision-history.html
```

Komut mevcut veritabanını salt okunur açar. Kimliği, mağaza üyeliğini ve rapor zincirini pilot kapsamına göre denetler. Aktör adı güvenilir yerel operatörden gelir. HTML dosyası rapor verisi içerir ve var olan bir hedefin üzerine yazılmaz.

Görünüm kayıtlı revizyonları, onay referanslarını ve motor sürümlerini gösterir. Birim maliyet farkı yalnız değer değişen tarih aralıklarında, katkı farkı para birimi bazında gösterilir. Fark yönü sonra eksi önce. Bir tarafta değer yoksa fark tanımsızdır. Raporlar yeniden hesaplanmaz. Tarayıcı arayüzü Türkçedir. Raporda Önce ve Sonra listelerini değiştirerek kayıtlı çiftleri karşılaştırın. Açılışta son iki revizyon seçilir. Önceki komut biçimindeki iki revizyon numarası isteğe bağlı açılış seçimi olarak kullanılabilir. HTML yalnız oluşturulduğu anda erişilebilen katalog ve katkı verilerini içerir. Yeni kayıtlar için yeni bir HTML üretin.

## Canlı yerel görünüm

```sh
python -m profitradar.live_revision_view pilot.sqlite alice tenant-a shop batch-1
```

Komutun yazdığı yerel adresi tarayıcıda açın. Sayfa her üç saniyede SQLite'tan revizyonları okur. Yeni revizyonlar geçmişe ve açılır listelere eklenir. Seçili karşılaştırma korunur. Bağlantı kaybında son başarılı görüntü işaretlenir. Üyelik kaldırılırsa ekran veriyi temizler.

Oturum yalnız 127.0.0.1 üzerinde ve başlatırken seçilen aktör, tenant, mağaza ve rapor zinciri için çalışır. Yerel adres oturum anahtarı içerir ve paylaşılmamalıdır. Aktör kimliğini güvenilir yerel operatör sağlar. Her okumada üyelik tekrar doğrulanır. Bu yerel pilot üretim oturum açma hizmeti değildir. Sunucuyu durdurmak için Control-C kullanın. Statik HTML dışa aktarımı kullanılmaya devam eder.

## SupplierGuard teklif onayı

Güvenilir yerel operatör, mevcut üyeliğin üzerine `FinanceRevisions(Path("pilot.sqlite")).grant_cost_approval("alice", "tenant-a", "shop")` çağrısıyla onay yetkisi verir. Ardından canlı görünümü `--enable-approvals` seçeneğiyle başlatır. Bu seçenek tek başına yetki vermez.

Teklif satırında kaynak, varyant ve tutarları inceleyin. Yürürlük tarihini seçip **Onayla ve revizyon oluştur** düğmesine basın. İşlem başarırsa yeni revizyon canlı listede görünür. Aynı onayı aynı zincirde tekrar göndermek ilk sonucu döndürür. Başarısız hesap onayı ve revizyonu birlikte geri alır. Önceki raporlar ayrı kayıt olarak kalır.

### SupplierGuard CSV dosyası içe aktarma

SupplierGuard'da üretilen maliyet raporunu ve raporda kullanılan güncel maliyet listesinin gözlem tarihini seçin. **CSV içe aktar** ile değişen maliyetler teklif listesine eklenir. Standart ve Türkçe Excel CSV biçimleri desteklenir. Gözlem tarihi, teklifi onaylarken seçilen yürürlük tarihinden ayrıdır.

Tedarikçi kimliği ve SKU tek bir mağaza varyantına eşlenmeli. Raporun varyantı kayıtlı eşlemeyle aynı olmalı. Hatalı satır aktarımın tamamını geri alır. Maliyeti değişmeyen satırlar teklif oluşturmaz. Gözlem günü, varyant, tedarikçi, SKU, para birimi ve iki maliyet aynıysa dosya biçimi veya satır sırası değişse de teklif kimliği aynıdır. Yeni teklifler onay bekler.

Kabul örnekleri SupplierGuard CLI ile sürümlü sentetik örneklerden üretilen gerçek çıktının başlık ve ilk dört veri satırıdır. Tarayıcı aktarımı yerel ve mağaza kapsamlıdır.

### Tarayıcıdan SKU eşleme

**SKU eşlemelerini yönet** bölümünden kayıtlı eşlemeleri listeleyin, yeni eşleme ekleyin veya var olanı değiştirin ya da silin. Yazma işlemleri mevcut maliyet onay yetkisini gerektirir. Aynı SKU başka bir oturumda düzenlendiyse eski listeyle yapılan değişiklik reddedilir.

CSV aktarımı, değişen maliyet satırlarında eksik eşleme, birden fazla aday ve varyant uyuşmazlığını satır numarasıyla gösterir. Rapordaki varyantı ve kayıtlı adayları doğrulayıp **Eşlemeyi kaydet** seçin. Dosya ve tarih seçili kalır. Ardından **CSV içe aktar** ile aynı dosyayı tekrar gönderin. Eşleme kaydı, maliyet teklifini onaylamaz veya rapor revizyonu oluşturmaz.

## AdProfit kampanya katkısı

Yeni bir finance batch kaydedilirken isteğe bağlı `campaign_assignments` dizisi eklenebilir. Her kayıt `order_id`, `channel` ve `campaign` taşır. Mevcut `order_id,channel,campaign` CSV biçimi `profitradar.adprofit.with_campaign_csv(batch, path)` ile batch'e eklenir. Tek sipariş bir kez eşlenir. Bilinmeyen veya tekrar eşlenen sipariş reddedilir.

AdProfit bölümü seçili revizyonların kampanya katkılarını karşılaştırır. Farkı olan kampanyalar üstte görünür. SKU maliyet onayı yürürlük tarihine göre mevcut sipariş katkısını değiştirir. Kampanya ve reklam gideri atamaları revizyon boyunca aynıdır. Birden fazla kalemi olan sipariş bir kez kampanyaya girer. Kampanya ataması olmayan siparişler Eşleştirilmemiş satırında kalır. Bu satırlar dahil kampanya toplamı mağaza katkısına eşittir.

Kampanya bilgisi olmadan kaydedilmiş revizyonların katkısı tamamıyla Eşleştirilmemiş görünür. Kampanya eşlemesi bu pilotta yeni batch hazırlanırken girilir. Eski kayıtlara otomatik ilişkilendirme yapılmaz.

## MarginSimulator fiyat senaryosu

Canlı ekranda **Sonra** alanından onaylı maliyeti içeren revizyonu seçin. MarginSimulator bölümünde SKU, para birimi ve satış tarihini belirleyin. Varsayılan tarih seçilen maliyetin yürürlük başlangıcıdır. Kargo, reklam, diğer gider ve sabit komisyon bir adet içindir. Yüzdesel komisyon vergi hariç satış fiyatına uygulanır ve en küçük para birimine yukarı yuvarlanır. Vergi, iade ve müşteriden alınan kargo bedeli senaryoya dahil değildir.

Çıktı, sıfır veya pozitif katkı veren asgari pozitif satış fiyatını ve seçilen hedef katkı oranını karşılayan asgari fiyatı gösterir. Oran katkı / net satış üzerinden mevcut Python motoruyla doğrulanır. Ekrandaki oran iki ondalık gösterilse de fiyat aramasında tam değer kullanılır. Komisyon ile hedef oran toplamı %100'ün altında olmalı. Onaylı maliyet seçilen günde geçerli olmalıdır. Hesap mevcut revizyon ve fiyat kayıtlarını değiştirmez.

## PriceSpy · İzinli fiyat karşılaştırması

Güvenilir yerel operatör, kullanmaya yetkili olduğu veri kaynağını mağaza kapsamında tanımlar ve kaynaktan aldığı CSV'yi içe aktarır.

```sh
python -m profitradar.price_spy pilot.sqlite alice tenant-a shop allow partner-feed
python -m profitradar.price_spy pilot.sqlite alice tenant-a shop import competitor-prices.csv
```

CSV başlığı `source_id,competitor,variant_id,currency,price,observed_at,price_basis,source_ref`. Varyant mağazadaki karşılaştırılabilir ürüne önceden eşlenmiş olmalıdır. Fiyat tek adet, vergi ve kargo hariç olmalı ve `price_basis` alanı `net_ex_tax_item` olmalıdır. Örnek zaman damgası `2026-12-26T10:00:00+03:00`. Kaynak referansı gözlemin izini taşır. PriceSpy kaynak adresine istek göndermez. Aynı gözlem yeniden yüklenebilir. İçeriği değişen aynı anahtar hata verir. Dosyada izinsiz kaynak bulunursa yükleme geri alınır.

MarginSimulator fiyatı hesapladığında, PriceSpy aynı varyant ve para birimi için senaryo tarihine kadar kaydedilmiş en son izinli gözlemi kaynak ve rakip başına gösterir. Yedi günden eski gözlemler işaretlenir. Fark formülü rakip fiyatı eksi ilgili eşiktir. Bir kaynak için `revoke partner-feed` komutu gözlemleri kıyastan çıkarır. Karşılaştırma fiyat veya rapor kaydında değişiklik yapmaz.

## BulkEditor · Yerel fiyat önerisi

Güvenilir yerel operatör, mevcut mağaza üyesine ayrı fiyat yazma yetkisi verir ve SKU'nun güncel vergi hariç birim fiyatını girer.

```sh
python -m profitradar.bulk_editor pilot.sqlite alice tenant-a shop grant
python -m profitradar.bulk_editor pilot.sqlite alice tenant-a shop seed SKU-01 EUR 80.00
python -m profitradar.live_revision_view pilot.sqlite alice tenant-a shop batch-1 --enable-bulk-editor
```

En güncel revizyonda MarginSimulator hesabını çalıştırın. **Fiyat önerisini önizle** seçeneği, hedef katkı fiyatını önerir ve PriceSpy'ın izinli gözlem bağlamını saklar. Önizleme mevcut fiyatı, başabaş fiyatını ve güncel rakip kıyasını gösterir. Eski gözlemler önerilen fiyatın belirleyicisi değildir. Maliyet tarihi senaryoya aittir. Yerel fiyat açık onay verildiğinde hemen uygulanır.

Onay kutusunu işaretleyip **Onayla ve yerel fiyatı uygula** düğmesine basın. Öneri 15 dakika geçerlidir. Katalog fiyatı veya rapor revizyonu değişirse yeniden önizleme gerekir. Uygulama aktörü, zaman ve katalog sürümü saklanır. Aynı onay tekrar edildiğinde ilk sonuç döner. Bu pilot tek SKU fiyatını yerel SQLite kataloğuna yazar. Shopify'a yazmaz ve finansal raporları yeniden oluşturmaz.

### Shopify geliştirme mağazası

Canlı ekranı `--enable-bulk-editor --shopify-test` ile açın. Sunucu ortamında `NEXVORA_SHOPIFY_SHOP` (mağazanın myshopify.com alan adı), `NEXVORA_SHOPIFY_ADMIN_TOKEN` (Admin API erişim belirteci) ve `NEXVORA_SHOPIFY_VARIANTS` (yerel varyant → Shopify GID JSON eşlemesi) bulunmalıdır. Örnek eşleme `{"SKU-01":"gid://shopify/ProductVariant/123"}`. Fiyat yazma rolü mevcut BulkEditor yetkisiyle verilir.

Adaptör [Admin GraphQL](https://shopify.dev/docs/api/admin-graphql/latest/mutations/productVariantsBulkUpdate) kullanır. Shopify tarafında ürün okuma ve yazma yetkileri ile varyant düzenleme izni gerekir. Yalnız Shopify'ın geliştirme mağazası olarak bildirdiği, para birimi eşleşen ve vergi hariç fiyat kullanan mağaza kabul edilir. Önizleme Shopify'daki güncel fiyatı gösterir. Ekrandaki açık onaydan sonra tek varyantın fiyatı değişir. Yerel katalog ayrı kalır.

Onay kaydı ağ yazımından önce kalıcı hale gelir. Aynı öneri ikinci mutasyon göndermez. Yanıt belirsizse tekrar onay fiyatı okuyarak doğrular. Bekleyen onay aynı varyant için yeni bir yazmayı engeller. Fiyat doğrulanmadığında işlemi Shopify Admin üzerinden inceleyin. Yazma öncesindeki son okuma eşzamanlı dış fiyat değişikliklerini tamamen engellemez. Test varyantını bu doğrulama sırasında başka araçlarla düzenlemeyin.

### Shopify fiyat geçmişi ve geri alma

Shopify test modu, zincirdeki gönderilen ve doğrulanmış fiyat işlemlerini önceki fiyat, yeni fiyat, onaylayan kişi ve onay zamanı ile gösterir. Geri alma önerisi, son doğrulanmış değişikliğin eski fiyatını hedefler. Güncel Shopify fiyatı, mağaza ve varyant yeniden kontrol edilir. Daha yeni işlem varsa eski kayıt geri alınamaz.

**Geri almayı önizle** seçeneği Shopify'a yazmaz. Ayrı onay kutusunu işaretleyip **Onayla ve eski fiyatı uygula** seçin. Geri alma ayrı bir geçmiş kaydıdır ve ilk fiyat değişikliği kaydı okunabilir kalır. Aynı öneri tekrar gönderildiğinde ikinci yazma yapılmaz. Sonuç belirsizse tekrar yalnızca Shopify fiyatını kontrol eder.

### Shopify toplu SKU fiyatı

Shopify test modu 2–10 farklı SKU için tek toplu onay alır. MarginSimulator ile her SKU'yu hesaplayıp **Hesaplanan SKU’yu listeye ekle** seçin. Tüm SKU’lar aynı rapor revizyonundan gelmeli. **Toplu önizle** güncel ve önerilen fiyatları gösterir. Onay kutusunu işaretleyerek toplu işlemi başlatın.

Her SKU Shopify'da ayrı bir yazma ve doğrulama kaydı taşır. Toplu onaydan sonraki ön kontrolde herhangi bir SKU doğrulanamazsa hiç fiyat gönderilmez. Yazım başladıktan sonra sonuç belirsiz kalırsa sonraki SKU’lar gönderilmez. Önceki doğrulanmış fiyatlar geçmişte kalır. Aynı toplu istek kaydı döndürür ve fiyatları yeniden göndermez. İşlem yarıda kesilirse sonuçlar incelenene kadar yeni bir toplu teklif oluşturmayın. Önceki başarılı satırlar fiyat geçmişinden ayrı ayrı geri alınabilir.

#### Yarım kalan toplu işlemi sürdürme

**Yarım kalan işlemler** bölümünde **Gönderilmeyenleri önizle** seçin. Eski işlem hâlâ çalışıyor görünüyorsa **İşlemi durdur ve kalanları önizle** düğmesi henüz başlamayan eski yazımları durdurur. Shopify yazım kaydı olan satırlar, sonuçları belirsiz olsa bile yeni öneriye girmez. Yalnız kalıcı kayda göre gönderilmemiş SKU’lar listelenir. Tek SKU kalmışsa da devam edilebilir.

Devam önizlemesi güncel Shopify fiyatını ve son rapor revizyonundan hesaplanan fiyatı kullanır. Orijinal Shopify hedefi değişmişse öneri reddedilir. Yeni önizlemeyi inceleyip onay kutusunu yeniden işaretleyin. İlk toplu onayın ve devam onayının tekrarı yeni yazma göndermez. Belirsiz gönderimler için Shopify fiyat geçmişi ve yönetim panelindeki durumu inceleyin.

**Toplu işlem geçmişi** son 20 onayı ve her SKU’nun önceki fiyatını, onaylanan fiyatını ve gönderim sonucunu gösterir. Devam kayıtları ilk işlemin numarasını taşır. Geçmiş ekranı SQLite kayıtlarını okur ve Shopify’a istek göndermez.

## Shopify test siparişlerini içe aktarma

Masaüstü Nexvora klasöründeki `Shopify-Siparis-Aktarimi.command` dosyası Shopify geliştirme mağazasından `read_orders` ile yalnız test siparişlerini alır. İlk aktarımın hemen ardından tekrar okuyup yeni, güncellenmiş ve aynı sipariş sayılarını gösterir. Pencere açıkken 60 saniyede bir tekrar aktarır. Mağazaya sipariş veya fiyat yazmaz.

Kayıtlar `.shopify-order-pilot/shopify-test-orders.sqlite` dosyasındadır. Mağaza, tenant ve Shopify sipariş GID’si birlikte benzersizdir. Daha yeni Shopify sürümü aynı kaydı günceller. İçe aktarma tüm sayfalar başarılı olunca kaydedilir. Sayfa sınırı sipariş ve sipariş kalemi bağlantısı başına 20’dir. Yalnız Shopify'ın `read_orders` ile erişilebilir kıldığı siparişler alınır.

Bu pilot finansal kaynak verisini yerel sipariş kaydında tutar. Kişi ve adres alanlarını sorgulamaz. Maliyet, işletme gideri ve iade muhasebesi doğrulanmadan bu kayıtlar katkı raporuna yansımaz.

**ProfitRadar-Siparisler.command** dosyasını açarak aktarılan Shopify test siparişlerini tarayıcıda inceleyin. Ekran, aktarım aracıyla aynı SQLite dosyasını salt okunur açar, her 10 saniyede bir yenilenir ve sipariş ID’si, tarih, ödeme durumu, kalem sayısı, güncel Shopify toplamı ve iade tutarını gösterir. Açılış için Shopify kimlik bilgisi gerekmez.

Finans revizyon ekranından aynı görünüme ulaşmak için canlı görünüm komutuna `--shopify-orders /path/to/shopify-test-orders.sqlite nexvora-test.myshopify.com` eklenebilir. Kullanıcının ve mağazanın kapsamı her iki kayıt kaynağında doğrulanır.

### Tarihsel maliyet ve sipariş katkısı

`ProfitRadar-Siparisler.command` Masaüstü Nexvora klasöründe isteğe bağlı `ProfitRadar-SKU-Maliyetleri.csv` ve `ProfitRadar-Siparis-Giderleri.csv` dosyalarını okur. İlk dosyanın başlığı `sku,currency,unit_cost,valid_from`. Maliyetler para birimi ve yürürlük tarihine göre seçilir. Shopify varyant GID’siyle tanımlı satır varsa o kimlik kullanılır. Gider dosyası başlığı `order_id,currency,shipping_cost,fees,ads,other_cost,refund,recovered_cost`. `order_id` alanına tam Shopify sipariş GID’si yazılır. Yalnız gerçekten sıfır olan gider alanlarına 0 yazılır. Masaüstü sipariş ekranı Türkiye test mağazası için varsayılan olarak Europe/Istanbul kullanır. `NEXVORA_ORDER_TIMEZONE` ile ayarlanabilir.

Finans revizyon ekranına bağlı sipariş ekranı, maliyet CSV’si verilmemişse kapsam dahilindeki en son revizyonun tarihsel kataloğunu okur. Giderler için `--shopify-expenses`, dosyadan maliyet vermek için `--shopify-costs`, mağaza günü için `--shopify-timezone Europe/Istanbul` kullanılır.

Ödenmiş, iadesiz, kalem miktarı tutarlı siparişlerde Shopify toplamı vergi ve kargoyla uzlaştırıldıktan sonra mevcut finans motoru katkıyı hesaplar. Maliyet veya gider eksikse katkı boş kalır. İade ve mutabakat gerektiren tutarlar uyarıyla gösterilir.

**Eksik SKU maliyetleri** bölümünde birim maliyeti ve yürürlük başlangıcını girip **Maliyeti kaydet** seçin. Eksik siparişin mağaza günü başlangıç olarak önerilir. Aynı maliyet ve tarih tekrar gönderilirse ikinci kayıt oluşmaz. Yeni kayıt katalogdaki boşluğu doldurur ve önceki günleri veya mevcut maliyetleri değiştirmez. Kayıt sonrasında sipariş tablosu otomatik yenilenir. Giderleri eksik siparişlerin katkısı gider verisi tamamlanana kadar boş kalır.

Maliyet girişi yerel sipariş veritabanında saklanır ve Shopify’a istek göndermez. Masaüstü sipariş aracı yerel operatör yetkisini açar. Finans revizyon ekranında kullanmak için `--enable-order-costs` seçilir ve operatöre sipariş veritabanında maliyet onay yetkisi verilir. Bu kayıtlar Shopify sipariş ekranının yerel kataloğunda kalır.

**Eksik sipariş giderleri** bölümünde kargo, komisyon, reklam ve diğer giderler siparişin kendi para biriminde kaydedilir. Gider yoksa ilgili alana açıkça 0 yazılır. Boş alan kayıt oluşturmaz. Katkı, giderler tamamlandığında ve diğer finansal girdiler uygunsa yenilenir. Ekran kaydı yalnız yerel gider boşluğunu doldurur ve CSV’den gelen gider kaydının üzerine yazmaz. Aynı kayıt tekrarlandığında ikinci gider satırı oluşmaz.

**Dönem özeti** mağaza saatinde seçilen başlangıç ve bitiş günlerini dahil eder. Net satış, ürün maliyeti, diğer sipariş giderleri ve toplam katkı her para birimi için yalnız katkısı hesaplanabilen siparişlerden toplanır. SKU maliyeti, sipariş gideri veya mutabakat bilgisi eksik olan siparişler nedenleriyle birlikte **Özet dışı siparişler** bölümündedir. Formdan maliyet veya gider kaydedildiğinde seçili dönem korunur.

**Dönem karşılaştırması** için iki dönemin de başlangıç ve bitiş tarihlerini girin. Net satış, ürün maliyeti, giderler ve toplam katkı için fark ikinci dönem eksi ilk dönem olarak hesaplanır. Her dönem kendi tarih ve veri kapsamıyla değerlendirilir. Bir para birimi için dönemlerden birinde özete giren sipariş yoksa o dönem ve fark çizgiyle gösterilir. Özet dışı siparişler dönem bazında sayılır ve ayrıntıları açılabilir. İki aralık çakışırsa ortak sipariş her dönemin kendi toplamına bir kez girer.

**SKU bazında katkı farkı** her iki dönemde de özete giren sipariş bulunan para birimlerinde görünür. Test siparişleri satır bazında net gelir taşımadığı için net satış ve ortak sipariş giderleri SKU adetlerine göre dağıtılır. Ürün maliyeti sipariş gününün SKU maliyetinden gelir. Kuruş farkları mevcut ürün motorunda en büyük kalanla dağıtılır. Aynı siparişteki tekrarlanan SKU satırları birleştirilir. Eksik verili siparişin hiçbir satırı hesaba girmez. Ekran en çok artıran ve azaltan beş SKU’yu gösterir. Diğer değişimler açılabilir. Tüm SKU farklarının toplamı ile dönem katkı farkı ayrı sütunlarda karşılaştırılır.

SKU katkı farkı dört etkiye ayrılır. Önce satış adedi ilk dönemin birim katkısıyla değiştirilir. Ardından ikinci dönemin adedi üzerinden sırayla net satış, ürün maliyeti ve diğer giderlerin birim değerleri değiştirilir. Ara katkı değerleri para biriminin en küçük birimine yuvarlanır. Ardışık değerler arasındaki farklar toplandığında gerçek SKU katkı farkı elde edilir. SKU yalnız bir dönemde satıldıysa farkın tamamı adet etkisidir. Net katkı aynı kalıp etkiler birbirini dengelediyse SKU buna ayrılan satırlarda gösterilir.

**Katkı düşüşü uyarıları**, seçili iki dönemin TL karşılaştırması yenilendikçe ekranda hesaplanır. Varsayılan eşik 100 TL’dir ve tarih filtresinden değiştirilebilir. Düşüş eşik tutarına ulaştığında SKU, net katkı düşüşü, dört etkiden en olumsuz olanı ve o etkinin TL tutarı gösterilir. Dönemlerden birinde özet dışı siparişte bulunan SKU’lar uyarı üretmez. Eksik sipariş satırı SKU veya varyantla tanımlanamıyorsa karşılaştırma uyarısı gösterilmez.

**SKU uyarı geçmişi** ekranın yerel SQLite veritabanında son 50 kaydı gösterir. Karşılaştırma uygulandığında ve tarayıcı seçili karşılaştırmayı yenilediğinde oluşan uyarılar otomatik kaydedilir. Aynı tenant, mağaza, SKU ve sıralı dönem çifti için ilk tespit kaydı saklanır. Eşik veya hesaplanan değer sonradan değişirse mevcut geçmiş kaydı değişmez. Geçmişte ilk tespitin eşiği, net katkı farkı, ana etki ve UTC kayıt zamanı görünür. Finans revizyon ekranında geçmişi etkinleştirmek için Shopify sipariş kaynağıyla birlikte `--enable-alert-history` kullanılır.

**Açık SKU uyarıları** bölümünde yeni uyarılar **Okunmadı** olarak görünür. **Okundu işaretle** uyarıyı açık listede tutar. **Çözüldü işaretle** uyarıyı çözülme zamanı ile geçmişe taşır. Aynı SKU ve dönem karşılaştırması tekrar işlendiğinde çözülen kayıt açık listeye dönmez. Önceden kaydedilmiş uyarılar ilk açılışta okunmamış kabul edilir. Geçmiş ekranında son 50 çözülen kayıt gösterilir.

### Tek komutla yerel kabul provası

Masaüstü Nexvora klasöründeki `ProfitRadar-Pilot-Kabul.command` dosyasını açın veya repo içinden çalıştırın.

```sh
.venv/bin/python -B -m unittest -v tests.test_shopify_pilot_acceptance
```

Prova geçici bir SQLite veritabanı ve Shopify test yanıtlarıyla çalışır. Siparişleri iki kez aktarır, eksik maliyet ve gider durumunu kontrol eder, dönem katkı farkını doğrular, uyarıyı çözer ve bir SQLite yedeğini ayrı kopyada yeniden açar. Çözülen uyarının ikinci kayıt veya açık uyarı üretmediği de kontrol edilir. Shopify kimlik bilgisi veya canlı ağ bağlantısı gerektirmez.

### Canlı kabul için tek test siparişi

`Shopify-Tek-Siparis-Kabul.command` Nexvora Test geliştirme mağazasına `read_orders` ile bağlanır. Ödenmiş ve iadesiz bir TRY test siparişi seçip geçici bir ProfitRadar veritabanına iki kez aktarır. Beklenen sonuç ilk aktarımda 1 yeni sipariş, sonraki aktarımda 0 yeni ve 1 aynı sipariştir.

Doğrulama Shopify’ın gerçek sipariş ve vergi tutarlarıyla, yalnız kabul için tanımlanan 40 TL birim maliyet ve toplam 25 TL gideri kullanır. Bağımsız beklenen katkı ve ProfitRadar sonucu Terminal’de ayrı gösterilir. Geçici kayıt canlı pilot veritabanından ayrıdır ve hiçbir Shopify siparişi veya fiyatı değiştirilmez.

Pilotun kurulumu, aktarım, yedekleme ve geri yükleme masaüstündeki **ProfitRadar-Pilot.command** menüsünde toplanır. [Pilot işletim kılavuzu](SHOPIFY_PILOT.md)
