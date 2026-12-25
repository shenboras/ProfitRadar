# ProfitRadar 1.0.0 | macOS Apple Silicon

## Teslim kapsamı

Yerel doğrulama için oluşturulan 1.0.0 paketidir. Ticari yayına onay verilmedi. Kaynak kodda altı rapor modu, üç dil, Excel/PDF, lisans yönetimi ve pilot doğrulaması korunur. Paketlenmiş uygulama masaüstü arayüzünü içerir. Komut satırı ve yayıncı işlemleri kaynak projede çalışır.

- Teslim arşivi: [ProfitRadar macOS arm64 ZIP](dist/1.0.0/3/ProfitRadar-1.0.0-b3-local-macOS-arm64.zip)
- [SHA-256 özeti](dist/1.0.0/3/ProfitRadar-1.0.0-b3-local-macOS-arm64.sha256) ve [paket kontrol kaydı](dist/1.0.0/3/ProfitRadar-1.0.0-b3-local-macOS-arm64.json)
- Test ortamı: macOS 26.6.2, arm64, Python 3.14.3. Intel Mac, Windows, Linux, diğer macOS sürümleri ve temiz bir ikinci Mac üzerinde paket denenmedi.

## Kurulum ve ilk doğrulama

1. Arşivi kendi klasörüne açın. Önceki sürümün üzerine yazmayın. Yerel pakette Python çalışma zamanı bulunur. Ayrı Python kurulumu gerektirmez.
2. ProfitRadar.app dosyasını açın. macOS paketi engellerse güvenlik ayarlarını değiştirmeyin. Bu durumda kaynak projedeki doğrulanmış geliştirme ortamını kullanın ve dağıtım için imzalı sürümü bekleyin.
3. **Yardım** ekranında sürüm ve lisans durumunu kontrol edin. Standart CSV örneğinin katkısı 67 EUR ve katkı oranı %15,76 olmalıdır. Pro etkinse **Mutabakat** ile arşivdeki Controls/control_standard.csv dosyasını seçin.
4. Pro ile Shopify ürün katkısı örneğinde EUR 27 ve USD 10 katkı beklenir. Controls/control_shopify.csv ile doğrulayın. Excel ve PDF'yi yeni dosya adlarıyla kaydedin.
5. Sorun yaşanırsa uygulamayı kapatın ve sakladığınız önceki sürümü kullanın. Kaynak CSV'lere veya yerel lisans dosyasına müdahale etmeyin. Pilot kaydına yalnızca kimliksiz hata adımlarını ekleyin.

Yerel ad hoc imza ve SHA-256 karşılaştırması Apple yayıncı kimliği veya noter onayı sağlamaz. macOS klasör eşitlemesi Finder bilgisi ekleyebilir. Teslim için dist altındaki ara derleme klasörlerini değil, geçici klasörde tekrar açılıp doğrulanmış ZIP'i kullanın.

## Tekrar derleme

Komutlar ProfitRadar proje kökünde, temiz bir çalışma kopyasında çalıştırılır. Aynı sürüm adlı mevcut arşiv değiştirilmez. Yeni sürüm için profitradar/__init__.py içindeki __version__ ve BUILD_NUMBER değerlerini güncelleyin. Bu yerel derleme akışı Developer ID imzası üretmez.

```sh
python3 -m venv .build-env
.build-env/bin/python -m pip install -r requirements-macos-arm64.lock
.build-env/bin/python -m pip check
.build-env/bin/python -m tools.build_mac
.build-env/bin/python -m tools.release_mac
```

Derleme için pyinstaller ve çalışma zamanı paketleri ayrı sanal ortamdadır. requirements-build.txt doğrudan bağımlılıkları, requirements-macos-arm64.lock test edilen paket sürümlerini listeler. packaging_macos/examples.sha256 yalnızca incelenmiş sentetik CSV dosyalarını içerir. Örnekler değiştiğinde içerikleri inceleyin. Gerçek mağaza verilerini paketlemeyin. Lisans için yalnızca mevcutsa profitradar/issuer.pub kullanılır. Özel anahtar, müşteri lisansı ve yönetici modülü paket dışında kalır.

tools.release_mac geçici klasörde yerel imza ve paket içeriğini denetler. ZIP'i tekrar açar, aynı kontrolleri tekrarlar ve paket içinden --self-check çalıştırır. Bu işlem altı örneği kontrol CSV'leriyle karşılaştırır, her raporu üç dilde Tk üzerinde oluşturur ve 18 Excel ile 18 PDF dosyasını geçici klasöre yazar. Excel sayfa adlarını yeniden okur ve PDF dosya başlığını denetler. PDF metin ve sayfalama kontrolleri ayrıca kaynak testlerindedir.

## Ticari dağıtım kararı

| Kontrol | Durum |
| --- | --- |
| Yerel otomatik testler ve altı modun sentetik provası | Geçti |
| Paket kimliği, uygulama anahtarı kontrolü, örnek dosyalar ve özel dosyaların dışlanması | Geçti, yayıncı açık anahtarı yok |
| ZIP içinden başlatma ve yerel imza doğrulaması | Geçti |
| Gerçek mağaza mutabakatı, üç dilde katılımcı oturumu, kritik hata kapanışı | Bekliyor |
| Ticari Pro kapsamı ve fiyat | Onaylandı. Destek kanalı ve kullanım koşulları bekliyor |
| Yayıncı imza anahtarı kurulumu ve paket içinde gerçek Pro aktivasyonu | Bekliyor |
| Üçüncü taraf bildirimleri, lisans ve gizlilik incelemesi | Bildirimler eklendi, son inceleme bekliyor |
| Apple Developer ID ile dağıtım imzası ve noter onayı | Bekliyor |
| Temiz ikinci Mac'te kurulum ve güncelleme denemesi | Bekliyor |

Yayıncı anahtarı kurulumu [ana kılavuzda](README.md), saha kontrolleri [pilot kılavuzunda](pilot/README.md) açıklanır. Pro dağıtımı için açık anahtar eklenip paket yeniden oluşturulmalıdır. Apple dağıtımında [Apple'ın resmi noter onayı sürecini](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) izleyin. Yerel sign_local adımı dağıtım imzasının üzerine çalıştırılmamalıdır. İmzalı nihai paket değişirse arşiv testlerini ve dosya özeti üretimini yeniden uygulayın.

## 1.0.0 ticari yayın akışı

**Mevcut durum:** Yerel paket hazır. Ticari ZIP, noter belgesi ve satış onayı yok. Yerel ve ticari paketler farklı adlar taşır. Yerel paket ad hoc imzalıdır. Ticari araç bu paketi dönüştürmez, ayrı bir derleme yapar.

### 1. İşletme ve saha kontrolleri

[Onay şablonunu](packaging_macos/approvals.example.json) proje dışındaki özel bir dizine kopyalayın. Şablonun tamamı başlangıçta kapalıdır. Her maddeyi yalnızca ilgili işlem tamamlandığında true yapın. Dosya bir ekip beyanıdır. Denetim veya hukuk onayı sağlamaz.

| Alan | Gerekli karar veya kanıt |
| --- | --- |
| pilot | [Pilot kılavuzuna](pilot/README.md) göre gerçek mağaza mutabakatı, katılımcı testleri ve açık kritik hataların kapanışı |
| terms | Satıcı kimliği, fiyat, tahsilat, süre, yenileme, iade ve destek koşullarının işletmece onayı |
| privacy | Yerel lisans kaydı, sipariş ve rapor verileri, destek kanalı ve saklama politikasının değerlendirilmesi |
| third_party | Paket içindeki Contents/Resources/ThirdPartyNotices.txt ve dağıtılan diğer bileşenlerin lisans incelemesi |
| pro_policy | Standart ve Pro ürün kapsamı, yayıncı anahtarı sorumlusu, yedekleme, kayıp lisans ve cihaz politikası |

Pro ürün katkısı, reklam analizi, finansal mutabakat ve kişiselleştirilebilir Excel/PDF içerir. [Paket ve lisans işlemleri](PLANS.md) kılavuzuna bakın. Çevrimdışı lisansın uzaktan iptal, cihaz kotası ve otomatik ödeme özelliği bulunmaz. Ticari vaatleri buna göre belirleyin.

### 2. Yayıncı ve Apple anahtarları

- [Yayıncı kurulumunu](README.md#yayıncı-için-ilk-kurulum) yalnızca yetkili makinede uygulayın. Mevcut anahtar varsa yeni anahtar üretmeyin. Uygulamaya yalnızca 32 baytlık profitradar/issuer.pub girer. Aynı anahtarla güncel, kısa süreli bir test lisansı üretin. Bu lisansı proje dışında saklayın.
- Apple Developer hesabında Developer ID Application sertifikasını ve özel anahtarını imzalama makinesinin anahtar zincirinde hazır bulundurun. Kimliği öğrenmek için `security find-identity -v -p codesigning` komutunu kullanın.
- [Apple noter iş akışına](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow) göre yerel Keychain profili oluşturun. Örnek komut `xcrun notarytool store-credentials NexvoraNotary`. Kimlik bilgilerini komut satırına açık metin olarak kaydetmeyin. Kod deposuna ve sohbetlere özel anahtar, parola veya Apple kimlik bilgisi koymayın.

### 3. Ön kontrol ve imzalı deneme

Proje dizininde aşağıdaki örnek yolları kendi yerel dosyalarınıza göre değiştirin. Kimlik değerini anahtar zincirindeki tam adla değiştirin.

```sh
D="$HOME/NexvoraRelease"
IDENTITY="Developer ID Application: COMPANY NAME (TEAMID)"
release_args=(--identity "$IDENTITY" --test-license "$D/test.prlic" --approvals "$D/approvals.json")
.build-env/bin/python -m tools.commercial "${release_args[@]}"
.build-env/bin/python -m tools.commercial "${release_args[@]}" --dry-build
```

İlk komut yalnızca ön kontrolleri çalıştırır. İkinci komut Developer ID ile imzalı geçici bir paket oluşturur ve uygulamanın kendi lisans deposunu değiştirmeden ayrı bir kullanıcı dizininde Pro testini çalıştırır. Noter hizmetine paket göndermez. Zaman damgası için ağ bağlantısı gerekebilir. Sonuçların gerçek imza ortamında başarılı olduğunu doğrulayın.

### 4. Yalnızca yetkili Apple gönderimi

Aşağıdaki komut Apple'a uygulama arşivini gönderir. Apple yüklemesi için yetki olmadan çalıştırmayın. Müşterilere otomatik yayın yapmaz.

```sh
.build-env/bin/python -m tools.commercial "${release_args[@]}" --submit-to-apple NexvoraNotary
```

Araç Accepted yanıtı ve işlem kimliği ister. Bileti uygulamaya ekler ve stapler ile spctl kontrollerini çalıştırır. Son ZIP'i yeniden açar, paket imzasını, bileti, altı modu ve Pro testini yeniden doğrular. Başarılı olursa dist/1.0.0/3 altında ProfitRadar-1.0.0-macOS-arm64.zip ve aynı adlı SHA-256 ile JSON kayıtlarını oluşturur. Yerel paketin adında ayrıca local bulunur. Üretim arşivini yerel imzalama aracıyla tekrar imzalamayın.

### 5. Kullanıcı kabulü ve dağıtım

Nihai arşivi temiz bir ikinci Apple Silicon Mac'te normal dağıtım kanalından indirip güvenlik ayarlarını değiştirmeden açın. Temiz kurulum, RC1'den yükseltme, kayıtlı lisans, üç dil, kontrol CSV'leri ve Excel/PDF'yi sınayın. Anahtar veya müşteri verisi eklemeden sonuçları kaydedin. Test edilmemiş sistemleri destek kapsamına almayın. Başarısızlıkta yayını durdurun. Ticari yayın kararı ekipte kalır.

### Yerel doğrulama kaydı

- Kaynak ve masaüstü testleri, altı sentetik rapor ve yerel arşiv kontrolü çalıştırıldı. Geçici Pro testi için `.build-env/bin/python -m tools.check_pro_mac` kullanılır. Bu komut yalnızca geçici uygulama kopyasında tek kullanımlık test anahtarı kullanır.
- Ticari imza ve noter kontrol kodu simüle edilmiş yanıtlarla sınandı. Gerçek Apple kimliği ve yayıncı anahtarı ile çalıştırılmadı.
- Yeni çalışma konumu `~/Documents/GitHub/NEXVORA_TRIO/ProfitRadar`. Taşınmış ortamlarda komutları `.venv/bin/python -m ...` biçiminde çalıştırın. Yeni makinede sanal ortamları yeniden oluşturun.
