# İlk Shopify satıcısıyla ProfitRadar pilotu

İlk oturumun amacı, satıcının bir SKU’daki katkı düşüşünü bulup nedenini ve yapacağı kontrolü kendi cümlesiyle açıklamasıdır. İkinci amaç, kendi verisinde doğrulanmış bir fayda gördüğünde bu iş akışı için ödeme yapıp yapmayacağını ölçmektir. Bir satıcı, bir mağaza ve bir ana para birimiyle başlayın. İlk oturum için 35–45 dakika, ikinci temas için 7 gün önerilir.

## Pilot kapsamı

| Akış | Kullanılan veri | Kanıt |
|---|---|---|
| Kurulum ve uyarı provası | Geçici yerel demo veya geliştirme mağazasındaki test siparişleri | Satıcı raporu ve uyarıyı bulup doğru yorumlayabiliyor. |
| Satıcının verisinde doğrulama | Satıcının onayladığı, müşteri bilgileri çıkarılmış Shopify CSV’si, tarihli SKU maliyetleri ve giderleri | Yerel katkı raporu bağımsız kontrolle eşleşiyor. Satıcı kendi işinde uygulanabilir bir bulgu görüyor. |
| Satıcının siparişinden otomatik uyarıya | Satıcının onayladığı anonim Shopify CSV’si ve doğrulanmış maliyet ve giderler | Satıcının siparişi ayrı CSV pilotunda uyarıya kadar izlenir. Uçtan uca örnek testi geçti. Satıcı oturumu bekliyor. |

Shopify API bağlantısı geliştirme mağazasındaki test siparişleri içindir. Satıcı verisi için **ProfitRadar Pilot → Satıcı CSV pilotunu aç** seçeneğini kullanın. Satıcının onayladığı, müşteri bilgileri çıkarılmış dosyayı yükleyin. Mevcut masaüstü/CLI Shopify CSV raporunu bağımsız mutabakat için de kullanabilirsiniz. Demo uyarısı ile gerçek veride bulunan faydayı ayrı işaretleyin. Fiyat yazımı ilk satıcı oturumunun kapsamı dışındadır. [Anonim CSV giriş kılavuzu](../docs/SHOPIFY_PILOT.md)

## Satıcı seçimi ve oturum öncesi

- Shopify kullanıyor, aynı para biriminde karşılaştırılabilir iki kapanmış dönem gösterebiliyor ve en az birkaç ödenmiş, giderleri bilinen siparişi var.
- En az bir SKU’nun tarihli ürün maliyetini ve ilgili siparişlerin kargo, komisyon ve reklam giderlerini gösterebiliyor. Belirli bir dönemde maliyet artışı, indirim veya reklam harcaması değişimi yaşamış olması gerçek fayda testini kolaylaştırır.
- Oturumu mağaza sahibi ya da bu verileri görmeye yetkili kişiyle yapın. Siparişleri ve giderleri mağaza sahibinin bilgisayarında veya ayrı bir yerel pilot klasöründe tutun. Kimlik bilgilerini sohbete veya pilot formuna yazdırmayın. Pilot sonunda dosya saklama ve silme kararını satıcıyla netleştirin.
- Satıcının işletim sistemi ve kurulum yolu için oturumdan önce prova yapın. Bu depodaki `.command` başlangıç dosyaları Mac içindir. Uyumlu ortam hazır değilse ürün gezintisini ekran paylaşımıyla yapıp yerel kurulum durumunu ayrı kaydedin.
- Demo öncesi [yerel kabul provasını](../docs/SHOPIFY_PILOT.md) çalıştırın. Canlı mağaza erişimi açılacaksa desteklenen geliştirme mağazasında yalnız okuma kapsamı ve doğru mağaza adı kullanın.

## Oturum akışı

| Süre | Adım | Satıcının görevi ve gözlem |
|---|---|---|
| 0–5 dk | Başlangıç ölçümü | “Geçen hafta katkısı düşen bir ürünü nasıl buldun?” diye sorun. Satıcı mümkünse aynı kontrolü kendi yöntemiyle bir kez yapsın. Süreyi, kullanılan dosyaları ve çıkan kararı yazın. Gösteremiyorsa süreyi tahmin olarak işaretleyin. |
| 5–12 dk | Kurulum | Pilot ekranını açın. Satıcı mağaza, para birimi ve tarih kapsamını doğrulasın. Kurulum süresini ve geliştirici yardımı gerektiren noktaları kaydedin. |
| 12–22 dk | İlk katkı | Satıcı bir siparişi seçip vergi hariç net satış, yürürlükteki SKU maliyeti ve giderlerle katkıyı bağımsız kontrol etsin. Eksik maliyet/gider uyarısının nasıl tamamlandığını görsün. Gerçek veride fark varsa kaynağı araştırın ve kontrolü başarılı saymadan önce mutabakatı tamamlayın. |
| 22–32 dk | İlk katkı uyarısı | Demo verisinde iki dönem seçin. Satıcı eşik, SKU, düşüş tutarı ve ana olumsuz etkiyi bulup “neyi kontrol ederdin?” sorusuna yanıt versin. Uyarıyı okundu işaretlesin. Satıcının anonim CSV pilotunda doğrulanan uyarıyı ayrı kaydedin. |
| 32–45 dk | Karar ve sonraki temas | Faydayı ölçün, fiyat sorusunu sorun ve 7 gün sonrası için takip zamanı belirleyin. Hangi bilgiyi yeniden kontrol edeceğini ve bunun için yardım gerekip gerekmediğini kaydedin. |

### İlk uyarı için prova

Ayrı demo kopyasında ilk dönemi **26 Aralık 2026**, ikinci dönemi **27 Aralık 2026** seçin ve eşiği **100 TL** bırakın. 27 Aralık için 10508 numaralı siparişe kargo 35, komisyon 10, reklam 20 ve diğer gider 0 TL girin. 10509 numaralı siparişte demo giderlerinin tamamına 0 girin. Bu değerler prova girdileridir. İkinci dönemi düzenlemek için önce tek dönem olarak 27 Aralık’ı açın, ardından iki dönemi karşılaştırın. DEMO-2 uyarısı **558,05 TL katkı düşüşü** ve **satış adedi etkisi** gösterir. Satıcıya beklenen yanıtı görevi tamamladıktan sonra söyleyin.

## Fayda ve ödeme isteği ölçümü

### Fayda

- **Zaman:** Aynı katkı kontrolünün mevcut yöntemle ve ProfitRadar’la kaç dakika sürdüğünü kaydedin. Kurulum ve veri hazırlığını ayrı ölçün. Satıcı kendi yöntemini gösteremediyse zaman tasarrufu için doğrulanmış tutar yazmayın.
- **Doğrulanmış içgörü:** Satıcı bir SKU, dönem, TL etkisi ve kontrol edilecek nedeni kendi başına bulabiliyor mu? Bir senaryo raporda görünüyorsa bağımsız kaynaktan doğrulandı, araştırılıyor veya yanlış alarm olarak kaydedin. Ekrandaki katkı düşüşü tek başına ürünün kazandırdığı para sayılmaz.
- **Davranış ve sonuç:** Bulgu nedeniyle yapılan somut işlemi ve tarihini kaydedin. İlk takipte gerçekten yapılıp yapılmadığını ve sonucu sorun. İleriye dönük tahmini faydayı, sonradan kanıtlanmış finansal etkiden ayrı tutun. Karşılaştırma farklı dönem, fiyat, adet veya gider nedeniyle güvenilir değilse gerçekleşen etkiyi ölçülemedi olarak kaydedin.
- **Bakım yükü:** İlk kurulumda geliştiricinin harcadığı süreyi ve ikinci kullanımda gereken yardımı kaydedin. Satıcının tekrar bağımsız kullanımı ve geliştiricinin destek süresi pilot kararına birlikte girer.

### Ödeme

Önce “Bu bulgu için bugün ne kullanıyorsun ve ona ne ödüyorsun?” diye sorun. Sonra tek somut fiyat hipoteziyle ilerleyin:

> Bu katkı kontrolü kendi mağazanızın verisiyle çalıştığında, aylık 29 USD karşılığında kullanmaya başlamak ister misiniz? Evetse başlangıç tarihi ve satın alma adımı ne olur?

Yanıtı olduğu gibi kaydedin. **İlgi**, **şartlı kabul**, **tarihli taahhüt** ve **gerçek ödeme** ayrı sinyallerdir. Ödeme, tahsilat gerçekleştiğinde sayılır. Başlangıç tarihinin ve satın alma adımının teyidi, fiyat görüşmesini tekrar kullanım iddiasından ayırır. Ücretli teklif vermeden önce satıcı verisiyle vaat edilen akışın kullanım ve destek kapsamını açıkça belirleyin. **29 USD** mevcut fiyat hipotezidir.

## Pilot kararı

- **İlerle:** Satıcının verisinde en az bir katkı bulgusu bağımsız kontrolle eşleşti, satıcı uygulanabilir bir aksiyon tarif etti ve takipte tekrar kullanım veya somut satın alma adımı gösterdi.
- **Düzeltip tekrar dene:** Maliyet/gider hazırlığı veya kurulum sürtünmesi faydayı gölgeliyor. Bir engeli seçip aynı görevi yeniden ölçün.
- **Beklet:** Satıcının verisinde mutabakat kurulamadı, anlamlı aksiyon çıkmadı veya gösterilen faydanın tamamı demo verisindeydi.

[Oturum ve ölçüm formu](shopify-satici-oturum.md) · [Kurulum ve yedek kılavuzu](../docs/SHOPIFY_PILOT.md) · [CSV kontrol kılavuzu](README.md)
