# Nexvora License Manager

Yalnızca yayıncı için yerel macOS uygulaması. Müşteriye sadece kendi .prlic dosyasını ve uygun ProfitRadar paketini gönderin.

## İlk kullanım

1. dist/manager içindeki ZIP'i açıp uygulamayı çalıştırın. Paket Apple Silicon için yerel imzalıdır. Apple noter onayı yoktur.
2. Mevcut yayıncı için **Anahtarı aç** ile orijinal şifreli PEM dosyasını seçin. Yanındaki aynı kök adlı .sales.sqlite3 dosyasını koruyun. Kayıt eksikse yeni kayıt açmak lansman sayısını ve yenileme geçmişini sıfırdan başlatır. Önce yedekten dönün.
3. İlk defa kuruyorsanız **Yeni yayıncı oluştur** ile proje dışında korumalı bir klasör ve güçlü bir parola seçin. Parola kurtarma yoktur. Yeni anahtar eski anahtarın yerini tutmaz.
4. **Açık anahtar** ile issuer.pub kaydedin. ProfitRadar'ı bu anahtarla [yeniden paketleyin](../README.md#yayıncı-için-ilk-kurulum). Panelde anahtar oluşturmak mevcut ProfitRadar ZIP'ini değiştirmez.
5. **Müşteri ekle** ile değişmeyen, büyük ve küçük harfe duyarlı bir kod ve lisansa yazılacak adı kaydedin. Aynı kişiye ikinci kod açmayın.
6. Paketi, benzersiz işlem kodunu ve UTC başlangıç gününü girin. **Teklifi incele** ile adı, fiyatı ve son günü kontrol edin. Ücretli işlemde ödemeyi ayrıca doğruladıktan sonra onaylayın. Yeni bir .prlic dosya adı seçin. Satış kaydı ödeme sağlayıcısına bağlı değildir.
7. Yenilemede geçmişten müşteriyi seçip **Seçili müşteriyle devam et** düğmesini kullanın. Yeni işlem kodu ve doğru başlangıç gününü girin. Aynı müşteri koduyla Pro seçimi otomatik olarak [yenileme kurallarını](../PLANS.md) kullanır.
8. Dosya kaybolursa geçmişten **Seçili lisansı kaydet** ile tekrar alın. Yeni satış açmayın. Çevrimdışı lisanslar uzaktan iptal edilemez.
9. Bilgisayardan ayrılırken **Kilitle** veya uygulamayı kapatın. Otomatik kilit yoktur.

## Yedekleme

Tek bir ana kayıt kullanın. CLI ile sırayla çalışabilirsiniz. CLI satışlarından sonra paneli kilitleyip yeniden açın. **Kayıtları yedekle** müşteri ve satışların tutarlı bir SQLite kopyasını oluşturur. Bu dosya şifresizdir. Erişimi kısıtlı şifreli depolamada tutun. Şifreli PEM dosyasını ayrıca yedekleyin. Geri dönüş için paneli kapatın, ayrı bir klasörde örneğin issuer.pem ve issuer.sales.sqlite3 adlarıyla eşleştirin. Anahtarı açıp kayıt sayısını ve son işlemi doğrulayın. Eski ve yeni kopyaları eş zamanlı kullanmayın.

## Geliştirme

ProfitRadar kökünde lisans bağımlılıkları kurulu ortamı kullanın.

```sh
.venv/bin/python -m license_manager.gui
.venv/bin/python -m unittest tests.test_manager tests.manager_desktop
bash license_manager/build.sh
```

Derleme mevcut .build-env ortamını kullanır ve dist/manager altındaki yönetici ZIP'ini yeniler.
