# ProfitRadar 1.0.0-rc1 | macOS Apple Silicon

## Teslim kapsamı

Yerel pilot için oluşturulan sürüm adayıdır. Ticari yayına onay verilmedi. Kaynak kodda altı rapor modu, üç dil, Excel/PDF, lisans yönetimi ve pilot doğrulaması korunur. Paketlenmiş uygulama masaüstü arayüzünü içerir. Komut satırı ve yayıncı işlemleri kaynak projede çalışır.

- Teslim arşivi: [ProfitRadar macOS arm64 ZIP](dist/1.0.0-rc1/ProfitRadar-1.0.0-rc1-macOS-arm64.zip)
- [SHA-256 özeti](dist/1.0.0-rc1/ProfitRadar-1.0.0-rc1-macOS-arm64.sha256) ve [paket kontrol kaydı](dist/1.0.0-rc1/ProfitRadar-1.0.0-rc1-macOS-arm64.json)
- Test ortamı: macOS 26.6.2, arm64, Python 3.14.3. Intel Mac, Windows, Linux, diğer macOS sürümleri ve temiz bir ikinci Mac üzerinde paket denenmedi.

## Kurulum ve ilk doğrulama

1. Arşivi kendi klasörüne açın. Önceki sürümün üzerine yazmayın. Yerel pakette Python çalışma zamanı bulunur. Ayrı Python kurulumu gerektirmez.
2. ProfitRadar.app dosyasını açın. macOS paketi engellerse güvenlik ayarlarını değiştirmeyin. Bu durumda kaynak projedeki doğrulanmış geliştirme ortamını kullanın ve dağıtım için imzalı sürümü bekleyin.
3. **Yardım** ekranında sürüm ve lisans durumunu kontrol edin. Standart CSV örneğinin katkısı 67 EUR ve katkı oranı %15,76 olmalıdır. **Mutabakat** ile arşivdeki Controls/control_standard.csv dosyasını seçin.
4. Shopify ürün katkısı örneğinde EUR 27 ve USD 10 katkı beklenir. Controls/control_shopify.csv ile doğrulayın. Excel ve PDF'yi yeni dosya adlarıyla kaydedin.
5. Sorun yaşanırsa uygulamayı kapatın ve sakladığınız önceki sürümü kullanın. Kaynak CSV'lere veya yerel lisans dosyasına müdahale etmeyin. Pilot kaydına yalnızca kimliksiz hata adımlarını ekleyin.

Yerel ad hoc imza ve SHA-256 karşılaştırması Apple yayıncı kimliği veya noter onayı sağlamaz. macOS Masaüstü eşitlemesi Finder bilgisi ekleyebilir. Teslim için dist altındaki ara derleme klasörlerini değil, geçici klasörde tekrar açılıp doğrulanmış ZIP'i kullanın.

## Tekrar derleme

Komutlar ProfitRadar proje kökünde, temiz bir çalışma kopyasında çalıştırılır. Aynı sürüm adlı mevcut arşiv değiştirilmez. Yeni aday için profitradar/__init__.py içindeki BUILD değerini artırın. Bu yerel derleme akışı Developer ID imzası üretmez.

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
| Ticari Pro kapsamı, fiyat, destek ve kullanım koşulları | İşletme kararı bekliyor |
| Yayıncı imza anahtarı kurulumu ve paket içinde gerçek Pro aktivasyonu | Bekliyor |
| Üçüncü taraf bildirimleri, lisans ve gizlilik incelemesi | Bildirimler eklendi, son inceleme bekliyor |
| Apple Developer ID ile dağıtım imzası ve noter onayı | Bekliyor |
| Temiz ikinci Mac'te kurulum ve güncelleme denemesi | Bekliyor |

Yayıncı anahtarı kurulumu [ana kılavuzda](README.md), saha kontrolleri [pilot kılavuzunda](pilot/README.md) açıklanır. Pro dağıtımı için açık anahtar eklenip paket yeniden oluşturulmalıdır. Apple dağıtımında [Apple'ın resmi noter onayı sürecini](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) izleyin. Yerel sign_local adımı dağıtım imzasının üzerine çalıştırılmamalıdır. İmzalı nihai paket değişirse arşiv testlerini ve dosya özeti üretimini yeniden uygulayın.
