# Ücret ödeyen mağaza perspektifi

Önerilen ilk segment, tek EUR mağazasında SKU maliyetini ve gönderi giderini mevcut kayıtlarından temin edebilen, her hafta reklam ve fiyat kararları alan işletme. Bu bir hipotez. P/pilot/README.md:1–10 sentetik prova bildiriyor. Kurucu kullanımı bağımsız ödeme isteği kanıtı sağlamaz.

|ID|Önem / sıra / gün|Kanıt ve müşteri etkisi|Öneri|
|---|---|---|---|
|U01|High P0 2–4|P/PLANS.md:3–13 ücretsiz planda zarar listesi var. C/reports.py:92–122 özet, oran, sıralama ve C/document.py:35–65 tablo üretir. Excel formülleri veya ChatGPT/Claude ile tek seferlik açıklama ve grafik kolay taklit edilebilir.|Ücret hipotezini tekrarlanabilir SKU mutabakatı, kayıp nedeni ve doğrulanmış düzeltme üzerinden test et.|
|U02|High P1 2–4|A/README.md:3–8 ve A/bridge.js:51–61 üç zorunlu Shopify dosyası ve isteğe bağlı kampanya. C/costs.py:24–49 sipariş gideri ister.|Her gün elle hazırlık terk sebebi → önce hataları toplu göster ve aynı maliyet sürümünü yeniden kullan. Hazırlık süresini ölç.|
|U03|High P1 3–5|C/engine.py:46–84 tek rapor, A/engine.py:48–53 göreli pencere. Çözüm durumu saklanmıyor.|Aynı zarar tekrar incelenir → yeni zarar, artan maliyet ve eksik SKU kuyruğu. İncelendi, düzeltildi ve tekrarlandı durumlarını ilişkilendir.|
|U04|Medium P1 1–2|A/README.md:5–8 arama listeyi etkiler, export tüm dönemi alır. C/reports.py:16–39 altı mod, A/bridge.js:62–67 seçili kampanya gösterimi.|Yanlış kapsam paylaşılabilir → önce dosya tipini sor, uygun analizleri kendiliğinden sun, dışa aktarma öncesi dönem ve satır sayısını yaz.|
|U05|High P0 1–2|A/engine.py:56–79 ürün tahmini ve temel kontrol farklı kapsamlarda. C/ads.py:19–48 siparişe yüklenen reklam.|Tahmin kesin kâr sanılırsa reklam kesme kararı hatalı olabilir → veri kapsamı, tahmin ve eksik harcamayı önemli tutarların yanında açıkla.|
|U06|Medium P2 1–2|A/graphics.js:6–14 dekoratif çizim, A/app.js:28–53 eğilim görünümü. P/PLANS.md:7–10 kişiselleştirme.|Ek görsel ve marka ayarı tek başına yenileme gerekçesi sunmaz → grafiği koru, yeni tema ve rapor süslemelerini ertele. İlk ekranda en büyük açıklanabilir farkı öne al.|

## Tekrar kullanım ve fayda deneyi

Satıcının cevap aradığı soru “Dünden beri hangi SKU neden para kaybettirdi ve hangi değişiklik işe yaradı?” Günlük veri güvenilir olduğunda yeni kayıp özeti anlamlı olur. Haftalık CSV kullananı günlük oturuma zorlamayın. Başlangıçta her hafta aynı kapsamda mutabakat ve kapatılan tek bir bulguyu takip edin.

- Risk altındaki katkı = negatif katkıların mutlak toplamı. P/examples/orders.csv örneğinde 20 EUR. Bu tutar tahsil edilmiş tasarruf sayılmaz.
- Doğrulanmış etki = karşılaştırılabilir adet × düzeltilmiş birim katkı farkı − uygulama maliyeti. Kur, ürün karması, reklam ve iade penceresini sabitleyin. Satış kaybını da dahil edin. Nedensellik belirsizse tahmin olarak bırakın.
- Zaman faydası = önceki hazırlık ve inceleme dakikaları − yeni toplam dakika. Eksik maliyet oranı, açıklanamayan fark, ikinci bağımsız yükleme, kapatılan bulgu ve gerçek ödeme ayrı ölçülmeli.
- Aynı siparişin reklam ve SKU kaybını iki kez toplamayın. Gerçek kullanıcı getirisi ve müşteri tutma oranı bilinmiyor.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
