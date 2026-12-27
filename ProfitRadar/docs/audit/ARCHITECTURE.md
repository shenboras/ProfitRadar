# Hedef mimari ve yatırım seçimleri

Öneri tek Python kod tabanında modüler uygulama. İlk aşamada yerel kullanım. C/engine.py:10–84, C/products.py:36–73 ve C/ads.py:19–70 deterministik hesap sınırı olarak korunabilir. C/reports.py:47–71 ve A/engine.py:27–99 için aynı kullanım senaryosu katmanı hedeflenmeli. React geçişi, ayrı servisler ve mesaj aracısı bu aşamanın bağımlılığı değil.

## Önerilen akış

1. CSV adaptörü → kaynak sözleşmesi doğrulaması → sürümlü ImportBatch → sipariş, kalem, iade ve maliyet kayıtları → ReportSnapshot → açıklanabilir fark → kullanıcı kararı. Masaüstünde ilk teslimat için raporla birlikte kaynak özeti yeterli olabilir.
2. Tekrarlı kullanım doğrulanırsa tek mağaza için yerel geçmiş. Anahtarlar store_id, source, external_id ve olay sürümünü kapsar. Tutarı currency ve minor_units olarak taşı. CostVersion için sku, para birimi, valid_from, valid_to ve kaynağı sakla. Çakışmayı reddet. Geriye dönük düzeltmeyi yeni rapor sürümü olarak kaydet.
3. Otomasyon gerekirse aynı uygulamada küçük HTTP giriş katmanı ve dayanıklı iş tablosu. Bağlantı yetkisini mağazayla sınırla, olay kaynağını doğrula, tekrarları tekilleştir, sırasız olayları versiyonla işle. Başarılı işlemle birlikte checkpoint ilerlet. Geç kalmış iadeler için dönemsel tamamlama ve toplam kıyası yap. Bağlantı kaldırma ve veri silme sürecini tasarla.
4. Alarmı yalnız eksiksiz görüntüden üret. Kural, mağaza, konu ve dönemle tekilleştir. Açık, onaylı, çözüldü durumları kullan. Gönderim hatası finansal kaydı geri almamalı. Herhangi bir uzak veri akışından önce S01 erişim testleri geçmeli.

|ID ve seçenek|Önem / sıra / gün|Mevcut kanıt ve değer|Öneri, bağımlılık ve bakım|
|---|---|---|---|
|A01 Tarihsel maliyet|High P0 4–7|C/costs.py:8–21 tek fiyat. Geçmiş karar güveni yüksek.|İlk yatırım, sürümlü katalog ve anlık maliyet. Bakım orta.|
|A02 Kayıp tespiti|High P1 3–5|C/engine.py:46–84 zarar var, neden geçmişi yok. Doğrudan karar değeri yüksek.|Önce ücret, kargo, reklam, maliyet farkı dökümü. A01 ve ortak kapsam gerekli. Bakım düşük.|
|A03 Sürekli izleme|High P1 4–7|A/engine.py:48–53 tek dönem. Tekrar değerini ölçmek gerekir.|Önce iki yükleme arasında fark. Otomatik çalışma A04 sonrası, veri gecikmesi izlemesiyle. Bakım orta.|
|A04 Shopify|High P2 12–22|C/shopify.py:46–107 CSV. Elle iş yüksekse değer yüksek.|Yalnız tekrar eden pilotta tek mağaza, salt okuma ve geçmiş doldurma. S01, A01 ve olay tekrarı testleri gerekli. Bakım yüksek.|
|A05 WooCommerce|Low P3 10–20|C/reports.py:16–39 mevcut modlarda yok. Talep bilinmiyor.|İkinci adaptörü satış kanıtına bağla. Eklenti çeşitliliği için örnek matris gerekir. Bakım yüksek.|
|A06 Ayarlanabilir kurallar|Medium P2 2–4|C/engine.py:65–84 sabit zarar sınırı. Gürültüyü azaltabilir.|A02 sonrası tek mağaza tutar eşiği ve sessiz süre, kural dili kurma. Bakım düşük.|
|A07 E-posta|Medium P2 2–4|A/bridge.js:46–50 yerel notice. Uygulama kapalıyken potansiyel değer.|A03, A06 ve onaylı alıcıyla tek özet, hassas ayrıntı gönderme. Teslimat bakımı orta.|
|A08 Telegram|Low P3 2–4|A/bridge.js:46–50 kanal yönetimi yok. Ek değer bilinmiyor.|Talep varsa doğrulanmış hesap eşleme ve ayrılma akışı. Bakım orta.|
|A09 SupplierGuard|Medium P2 3–6|S/supplierguard/models.py:8–12 bileşik anahtar, C/costs.py:8–21 farklı SKU. Maliyet değişimi değerli olabilir.|S/AGENTS.md:1–8 sınırına uygun sürümlü CSV ve açık SKU eşleme. Teklif fiyatını otomatik COGS yapma. Bakım orta.|
|A10 Çoklu mağaza|High P3 10–18|C/engine.py:10–22 Order üzerinde mağaza yok. İlk segment için değer düşük.|Veri anahtarına mağazayı erken ekle, ortak yönetimi S01 ve talep sonrasına bırak. Bakım yüksek.|
|A11 Abonelik|Medium P2 7–14|P/PLANS.md:3–13 süreli hak ve manuel yenileme. Tahsilat yüküne bağlı değer.|Ödeme kanıtı ardından sağlayıcı olayları, iptal, iade ve hak mutabakatı. Bakım yüksek.|
|A12 Yapay zekâ açıklaması|Low P3 5–10|C/reports.py:92–122 sayısal açıklama üretilebilir. Ek ödeme isteği belirsiz.|Önce şablon ve formül bağlantısı. Sonra yalnız izinli toplulaştırılmış veri ve sayı doğrulama. Bakım yüksek.|

Eforlar bağımlılıklar hariç ilk dar kapsamlı uygulama tahminleri. Dış sağlayıcı API uyumluluğu, izinleri ve maliyetleri incelenmedi. Taslak bir entegrasyon taahhüdü oluşturmaz.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
