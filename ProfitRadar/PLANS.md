# ProfitRadar 1.0.0 · Paketler ve yayıncı işlemleri

| Özellik | Standart | Pro |
| --- | --- | --- |
| Süre ve fiyat | Ücretsiz, süresiz | 12 ay, 79 € |
| Standart CSV, Shopify sipariş katkısı ve SKU maliyeti | Var | Var |
| Zararlı ve başabaş siparişler, üç dil, ayrı para birimleri | Var | Var |
| Ürün katkısı, reklam analizi, ROAS | — | Var |
| Gerçek verilerle finansal mutabakat | — | Var |
| Excel, PDF ve isteğe bağlı lisans sahibi adı | — | Var |
| Aktif dönemde güncellemeler ve öncelikli destek | — | Dahil |

İlk 50 farklı ücretli müşteri ilk 12 ay için 49 € öder. Sonraki ilk satışlar ve tüm ücretli yenilemeler 79 € tutarındadır. Deneme 14, pilot 30 takvim günü tam Pro erişimi verir. Ücretsiz dönemler kotayı kullanmaz. Cihaz kotası, üyelik, sipariş ücreti ve otomatik yenileme yoktur. Dosya boyutu ve satır güvenlik sınırları iki planda aynıdır. Destek ve sürüm teslimatı ekip tarafından yönetilir. Bir otomatik güncelleme hizmeti kurulmamıştır.

## Kullanıcı

Lisans penceresinden yayıncının imzaladığı .prlic dosyasını açın. Aynı işlem yenilemede de geçerlidir. Özel anahtar müşteriye verilmez. Uygulama ile dosya aynı yayıncının anahtarını kullanmalıdır. Bu çalışma için hazırlanan yerel ZIP'te üretim anahtarı yoktur. Ticari veya pilot dağıtıma başlamadan önce [yayıncı kurulumunu](README.md#yayıncı-için-ilk-kurulum) tamamlayıp uygulamayı tekrar derleyin.

```sh
.venv/bin/python -m profitradar.license_cli plans
.venv/bin/python -m profitradar.license_cli --lang en status
.venv/bin/python -m profitradar.license_cli activate "$HOME/Downloads/customer.prlic"
```

İlk ve son UTC günleri dahildir. Süre, lisansın üzerinde belirtilen tarihte başlar. Masaüstü uygulaması açılışta ve çalışırken dakikada bir durumu kontrol eder. Bitişe 30, 7 ve 1 gün kaldığında ve son gün yerel uyarı gösterir. Uygulama kapalıyken e-posta veya bildirim gönderilmez. Süre bitince Standart çalışır, kaynak CSV ve eski çıktılar silinmez. Eski v1 imzalı lisanslar kendi yayıncı anahtarıyla son günlerine kadar Pro olarak doğrulanır.

## Yayıncı

Lisans üretimini aynı korunan bilgisayarda, tek anahtar ve tek kayıtla yönetin. Üretim anahtarının yanında örneğin profitradar-issuer.sales.sqlite3 dosyası oluşturulur. SQLite yalnızca yönetici tarafında kullanılır. Bu dosyada müşteri kodu, lisans adı, işlem kodu, tutar, süre ve imzalı dosya **şifresiz** saklanır. Anahtar, parola ve satış kaydını koruyun. Araç kapalıyken kayıt dosyasının şifreli yedeklerini alın. Dosyayı taşımak veya silmek kota ve yenileme geçmişini kaybettirir. Birden fazla bağımsız kayıt arasında eşitleme yoktur.

Her müşteri için tek kalıcı müşteri kodu, her işlem için farklı işlem kodu kullanın. İki kod da büyük/küçük harfe duyarlıdır. Aynı müşteriye farklı bir kod vermek onu yeni müşteri olarak gösterir. Eski v1 dosyaları otomatik olarak satış kaydına aktarılmaz. Varsa önceki satışları kontrol etmeden yeni kayıtla lansman başlatmayın.

Aşağıdaki örnekleri yalnızca ilgili işlemi gerçekten yapmak istediğinizde çalıştırın. Her başarılı üretim kayda geçer. Ödeme hizmeti çağrılmaz. Tahsilatı siz doğrulayıp --paid-eur ile plan tutarını belirtirsiniz. Araç farklı tutarı reddeder. İlk 50 sırasını başarılı ilk ücretli lisans kayıtlarının sırası belirler.

```sh
KEY="$HOME/profitradar-issuer.pem"
TODAY="$(date -u +%F)"

# Deneme
.venv/bin/python -m tools.issuer issue --key "$KEY" --plan trial --paid-eur 0 \
  --owner "Demo Shop" --customer C001 --reference T001 --start "$TODAY" --out "$HOME/T001.prlic"

# Pilot
.venv/bin/python -m tools.issuer issue --key "$KEY" --plan pilot --paid-eur 0 \
  --owner "Pilot Shop" --customer C002 --reference P002 --start "$TODAY" --out "$HOME/P002.prlic"

# Lansman kapsamında ilk ücretli yıl
.venv/bin/python -m tools.issuer issue --key "$KEY" --plan pro --paid-eur 49 \
  --owner "Demo Shop" --customer C001 --reference SALE001 --start "$TODAY" --out "$HOME/SALE001.prlic"

# Yenileme, aynı müşteri kodu ve yeni işlem kodu
.venv/bin/python -m tools.issuer issue --key "$KEY" --plan pro --paid-eur 79 \
  --owner "Demo Shop" --customer C001 --reference R001 --start "$TODAY" --out "$HOME/R001.prlic"
```

İlk 50 dolunca yeni müşteriler için de --plan pro --paid-eur 79 kullanılır. Erken yenilemede lisans seçilen başlangıçtan itibaren geçerli olur, ücretli sürenin kalanına 12 ay eklenir. Süresi geçmişse başlangıçtan itibaren 12 ay verilir. 29 Şubat başlangıcı sonraki yılın 28 Şubat gününü içerir. Deneme ve pilot müşteri kodu başına birer kez, ilk ücretli işlemden önce üretilebilir.

Yanlışlıkla yeniden satış oluşturmamak için aynı işlemi tekrar verirken bütün ilk parametreleri (tarih dahil) koruyun ve yeni bir hedef dosyası seçin. Aynı işlem kodu ve bilgilerle kayıtlı imzalı dosya geri verilir. Başka bilgilerle aynı kod reddedilir. Dosya kaydı yarıda kesilirse yeni işlem kodu üretmeden önce aynı referansla tekrar deneyin.

## Kontrol

```sh
.venv/bin/python -m unittest discover
.venv/bin/python -m unittest tests.desktop
.build-env/bin/python -m tools.check_pro_mac
```

Son komut yalnızca yerel paket oluşturulduktan sonra geçici bir kopyada test yapar. Üretim anahtarı ve müşteri dosyaları kullanılmaz. Çevrimdışı doğrulama yerel saate ve dağıtılan uygulamanın bütünlüğüne bağlıdır. Cihazlar arası kullanım, iptal ve saat geri alma çevrimdışı olarak merkezi denetlenmez.

[Yayıncı masaüstü uygulaması ve yedekleme](license_manager/README.md)
