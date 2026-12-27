# Güvenlik ve veri bütünlüğü

Statik savunma incelemesi ve izole testler yapıldı. Üretim müşteri dosyası, anahtar, aktif lisans, gerçek satış veritabanı ve yedekler açılmadı. Sızma testi, bağımlılık açık taraması ve gerçek dağıtım onayı kapsam dışı. Critical sınıfında doğrulanmış olay yok. Bu ifade güvenlik garantisi sağlamaz.

## Güven sınırları

C/inputs.py:11–38,45–69 düzenli dosya, 128 MiB, 256 KiB, 250 bin satır ve 512 sütun sınırları uygular. C/excel.py:28–43 metni açıkça işler. A/bridge.js:2–6 metni DOM üzerinden kodlar. A/Main.swift:44–46 gezinmeyi, A/windows/Host.cs:70–76 yeni pencere ve gezinmeyi sınırlar. Bunlar tüm çıkışların bağımsız incelemesi yerine geçmez.

C/licensing.py:13–73 Ed25519 imza ve UTC süre kontrolü, C/license_store.py:14–64 yerel dosya değişimi, C/access.py:9–17 özellik yetkisi, C/export.py:15–20 çıktı öncesi kontrol sağlar. P/tools/sales.py:16–52 defterde BEGIN IMMEDIATE, yayıncı tutarlılığı ve aynı referansa aynı talepte önceki imzalı cevabı uygular. P/license_manager/backups.py:34–65,93–149 özet, şifreli DMG, doğrulama ve yeni klasöre dönüş içerir.

|ID|Önem / sıra / gün|Kanıt ve sınır|Etki → öneri|
|---|---|---|---|
|S01|High P0 SaaS 6–10|C/access.py:9–17 ve C/license_store.py:14–64 yerel hak kontrol eder. Kullanıcı oturumu ve mağaza üyeliği yok.|Ortak sunucuda veriler ayrılamaz → uzak veri kabulünden önce kimlik sağlayıcı, varsayılan ret, mağaza üyeliği ve çapraz erişim testleri. Yerel pilotta hesap açmak gerekmez.|
|S02|High P0 dağıtım 2–5|A/README.md:7–14 yerel imza ve noter sınırı. P/tools/commercial.py:16–49,67–104 ayrı yayın kontrolleri. A/windows/build.py:60–121 paket üretimi.|Pilot derlemesi dağıtım kanıtı sayılırsa kurulum güveni düşer → her platform için doğrulanmış yayıncı, temiz cihaz, sürüm özeti ve geri dönüş kapısı.|
|S03|Medium P1 2–3|A/engine.py:22–35,70–79 boyut ve mtime, isteğe bağlı stamp. Üst veri içerik bütünlüğünü kanıtlamaz.|Rapor ve kontrol farklı girdiden gelebilir → okunan baytların özetini dönem, katalog ve sürümle bağla, export/check için zorunlu tut.|
|S04|High P1 2–4|P/tools/sales.py:55–78 sales tablosunda reference anahtarı, teklif ve tutar alanları. P/license_manager/service.py:22–45 müşteri kayıtları. P/license_manager/backups.py:72–90 imza doğrulaması tüm ticari ilişkileri sınamaz.|Yetim müşteri veya fiyat uyuşmazlığı yenilemeyi etkiler → şema sürümü, tutar ve ilişki kontrolleri, eski defter için salt okunur tutarlılık raporu.|
|S05|High P0 ücretli satış 2–4|P/license_manager/gui.py:183–222,246–260,291–300 kayıt sonrası yedek. P/tools/sales.py:16–52 bağımsız yazma yolu.|Satış başarılı, yedek başarısız kalabilir → ayrı durum kaydı, aynı referansla güvenli tekrar, son doğrulanmış kopya uyarısı ve düzenli geri dönüş provası.|
|S06|High P1 1–3|P/tools/sales.py:24–34 yerel SQLite, P/license_manager/service.py:22–45 açık çalışma oturumu. P/license_manager/backups.py:93–149 arşiv koruması ayrı.|Cihaz kaybında işlem defteri ve aynı cihazdaki kopyalar birlikte kaybolabilir → disk ve klasör izinlerini doğrula, oturum kilidi ve kullanıcı onayıyla ayrı şifreli kopya planla.|
|S07|Medium P1 2–3|A/bridge.js:7–18, A/Main.swift:44–46,105–119, A/windows/Host.cs:70–108, A/engine.py:27–35,72–79 yerel köprü dosya işlemlerine bağlanıyor.|Beklenmeyen istek dosya veya hata bilgisi açığa çıkarabilir → host tarafından seçilmiş dosya tanıtıcıları, eylem başına şema ve kişisel bilgi içermeyen hata kodu. Yetkisiz erişim gözlenmedi.|

Dönüş provasında hedef yeni klasör olmalı. Satır sayısı, issuer eşleşmesi, işlem referansı, tutar, müşteri ilişkisi ve yeniden açma adımları belgelenmeli. Mevcut gerçek kopyaların sağlığı bilinmiyor.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
