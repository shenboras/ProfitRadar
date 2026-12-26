# Nexvora License Manager 0.2.1

Yalnızca yayıncı için yerel macOS uygulaması. Müşteriye sadece kendi .prlic dosyasını ve uygun ProfitRadar paketini gönderin.

## İlk kullanım

1. dist/manager içindeki Nexvora License Manager-0.2.1.zip dosyasını açıp uygulamayı çalıştırın. Paket Apple Silicon için yerel imzalıdır. Apple noter onayı yoktur.
2. Mevcut yayıncı için **Anahtarı aç** ile orijinal şifreli PEM dosyasını seçin. Yanındaki aynı kök adlı .sales.sqlite3 dosyasını koruyun. Kayıt eksikse yeni kayıt açmak lansman sayısını ve yenileme geçmişini sıfırdan başlatır. Önce yedekten dönün.
3. İlk defa kuruyorsanız **Yeni yayıncı oluştur** ile proje dışında korumalı bir klasör ve güçlü bir parola seçin. Parola kurtarma yoktur. Yeni anahtar eski anahtarın yerini tutmaz.
4. **Açık anahtar** ile issuer.pub kaydedin. ProfitRadar'ı bu anahtarla [yeniden paketleyin](../README.md#yayıncı-için-ilk-kurulum). Panelde anahtar oluşturmak mevcut ProfitRadar ZIP'ini değiştirmez.
5. **Müşteri ekle** ile değişmeyen, büyük ve küçük harfe duyarlı bir kod ve lisansa yazılacak adı kaydedin. Aynı kişiye ikinci kod açmayın.
6. Paketi, benzersiz işlem kodunu ve UTC başlangıç gününü girin. **Teklifi incele** ile adı, fiyatı ve son günü kontrol edin. Ücretli işlemde ödemeyi ayrıca doğruladıktan sonra onaylayın. Yeni bir .prlic dosya adı seçin. Satış kaydı ödeme sağlayıcısına bağlı değildir.
7. Yenilemede geçmişten müşteriyi seçip **Seçili müşteriyle devam et** düğmesini kullanın. Yeni işlem kodu ve doğru başlangıç gününü girin. Aynı müşteri koduyla Pro seçimi otomatik olarak [yenileme kurallarını](../PLANS.md) kullanır.
8. Dosya kaybolursa geçmişten **Seçili lisansı kaydet** ile tekrar alın. Yeni satış açmayın. Çevrimdışı lisanslar uzaktan iptal edilemez.
9. Bilgisayardan ayrılırken **Kilitle** veya uygulamayı kapatın. Otomatik kilit yoktur.

## Otomatik yedekleme

Paneli açarken yayıncı parolasından farklı bir yedek parolası girin ve doğrulayın. Bu parola yalnızca o oturumda üretilecek yedeklerde kullanılır. Eski yedek parolası otomatik doğrulanmaz veya değiştirilmez. Parolaları parola yöneticisinde saklayın. İptal ederseniz panel kilitli kalır.

Müşteri ekleme, ücretli satış, yenileme, pilot ve deneme lisansı kaydından sonra panel otomatik olarak yedek oluşturur. CLI işlemleri bunu tetiklemez. CLI kullandıysanız paneli yeniden açıp **Şimdi yedekle** seçeneğine basın. Yedek hatasında mevcut satış korunur. Satış işlemini tekrarlamadan **Şimdi yedekle** ile yeniden deneyin. Bilgisayar işlem sırasında kapanırsa son işlemi geçmişten kontrol edin ve yeniden yedekleyin.

Her seferinde ~/Nexvora Backups altında UTC zaman damgalı bir AES-256 DMG ve SHA-256 dosyası oluşur. DMG içinde şifreli özel anahtar, açık anahtar ve SQLite kaydı yer alır. Program görüntüyü salt okunur açıp içeriği kaynak kopyayla karşılaştırır. Yedekler otomatik silinmez. Disk alanını takip edin. Yerel yedek cihaz kaybını karşılamaz.

## Geri yükleme

1. Kilit ekranında veya panelde **Yedek geçmişi** ekranını açın. Eski DMG ve aynı isimli .sha256 dosyalarını birlikte koruyun. SHA-256 kontrolü yalnızca dosya bütünlüğünü sınar. Yalnızca kendi oluşturduğunuz güvenilir yedekleri kullanın.
2. **Ayrı klasöre geri yükle** seçin. Yedeğin oluşturulduğu tarihteki yedek parolasını ve yayıncı anahtarı parolasını girin. Kalıcı, erişimi kısıtlı bir konum seçin. Geri yüklenen veritabanı şifresizdir.
3. Onaydan sonra uygulama bütünlüğü, anahtar çiftini ve satış lisanslarını kontrol eder. Açık oturumda ayrıca yayıncı eşleşmesi zorunludur. Kilit ekranında yedekteki anahtar çifti doğrulanır. Oluşan Nexvora-Recovery klasöründeki issuer.pem dosyasını **Anahtarı aç** ile açın. Güncel veriler otomatik olarak değiştirilmez.
4. Son satışları ve müşteri sayısını karşılaştırın. Yedek tarihinden sonraki işlemler bu kopyaya dahil değildir. Aynı yayıncıyla iki farklı kayıt üzerinden satış yapmayın. v0.1 şifresiz SQLite yedeklerini orijinal PEM ile aynı kök adı kullanarak ayrı bir klasörde açabilir ve yeni biçimde yedekleyebilirsiniz.

## Geliştirme

ProfitRadar kökünde lisans bağımlılıkları kurulu ortamı kullanın.

```sh
.venv/bin/python -m license_manager.gui
.venv/bin/python -m unittest tests.test_manager tests.manager_desktop tests.manager_backup_mac
bash license_manager/build.sh
```

Derleme mevcut .build-env ortamını kullanır ve dist/manager altındaki yönetici ZIP'ini yeniler.
