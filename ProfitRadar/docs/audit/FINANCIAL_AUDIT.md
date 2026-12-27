# Finans motoru ve karar güvenilirliği

C/engine.py:10–34 uyarınca net satış = satış + müşteriden alınan kargo − iade. Değişken gider = düzeltilmiş ürün maliyeti + gönderim maliyeti + ücret + reklam + diğer. Katkı bu ikisinin farkıdır. Sabit gider, tahakkuk ve vergi sonrası işletme kârı çıkarılamaz. Aşağıdaki durumlar bu tanım içindir. Vergi beyanı doğrulanmadı.

|ID ve durum|Önem / sıra / gün|Kanıt ve sınır|Ticari etki → öneri|
|---|---|---|---|
|F01 COGS uygulanmış, tarih eksik|High P0 4–7|C/costs.py:8–21 tek (sku,currency), C/shopify.py:46–82 adet × birim. Yeni katalog eski satıra da uygulanır.|Yeniden raporlanan eski marj değişir → geçerlilik aralığı, çakışma kontrolü ve siparişe maliyet sürümü kaydet. Önce katalog özetini rapora sabitle.|
|F02 Eksik maliyet kısmen korunuyor|High P1 1–2|C/shopify.py:46–82 eksik SKU engeli, C/costs.py:14–20 ve C/reader.py:19–33 açık sıfırı kabul eder.|Bilinmeyen maliyeti sıfırla dolduran kullanıcı marjı şişirir → açık sıfır onayı ve eşleşmeyen SKU listesi.|
|F03 Kargo ve ödeme ücretleri uygulanmış|Medium P1 2–3|C/engine.py:23–34, C/costs.py:24–49, C/shopify.py:85–107 gelir ve gider ayrı, fees elle girilir. Ödeme sağlayıcı mutabakatı yok.|Eksik komisyon katkıyı artırır → gönderi ve ücret toplamlarını bağımsız kontrolle karşılaştır, ters ücretleri ayrı olay olarak tasarla.|
|F04 İndirim ve vergi koşullu|High P0 2–4|P/examples/shopify.csv:1–4, C/shopify.py:31–82, C/tables.py:12–31 Subtotal esas, Discount Amount ve Taxes ayrı işlenmiyor.|İndirim sonrası vergi hariç ara toplamda ikinci indirim gerekmez. Vergi dahil veya farklı tanımlı dosyada kıyas bozulur → içe aktarımda matrahı doğrulat, belirsiz formatı engelle ve örnek fatura ile sınırla.|
|F05 Tam ve kısmi iade kısmen uygulanmış|High P0 2–4|C/shopify.py:85–100 pozitif kaynak için pozitif düzeltme ve üst sınır arar. Aşağıdaki küçük tutarı kabul etti.|Eksik iade kaybı gizler → kaynak ile net iade arasındaki farkı vergi, kargo veya onaylı istisnayla açıkla. Brüt ve neti zorla eşitleme.|
|F06 Fiziksel dönüş eksik, denetim yetersiz|High P0 3–5|C/shopify.py:95–104 recovered_cost için ürün maliyeti tavanı var. C/engine.py:10–22 dönüş tarihi, adet ve stok durumu taşımıyor.|Dönmeyen malın maliyeti silinebilir → kanıtlı stok dönüşü veya gerekçeli istisna iste, orijinal kalemle bağla.|
|F07 Ürün katkısı tahmin|High P1 3–6|C/products.py:36–73 fiyat × adet, sıfırda adet ve kalan birim dağıtımı. Geri kazanım maliyete orantılı.|Tek SKU iadesi diğer ürüne dağılabilir → gerçek kalem varsa önce onu kullan, kalan dağıtımı tahmin diye işaretle.|
|F08 Reklam ve başabaş uygulanmış, kapsam sınırlı|High P1 2–4|C/ads.py:19–70, C/campaigns.py:10–23 siparişe atanmış harcama ve tek kampanya. C/reports.py:145–162 eşleşmeyen için ROAS yok.|Sipariş getirmeyen harcama görünmez. Net satış / reklam gideri nedensellik kanıtlamaz → platform toplamından atanmayan farkı göster, başabaş = net satış / reklam öncesi katkı yalnız pozitif paydada ve sabit marj varsayımıyla sun.|
|F09 Çoklu döviz çekirdekte var|Medium P2 1–2|C/reader.py:10–14 26 kod ve 0/2/3 basamak, C/engine.py:65–84 ayrı toplam, A/engine.py:43–47 EUR dışını reddeder.|Karma mağaza Aurora kullanamaz → pilotu EUR ile sınırla, sonra para birimi seçici. Kur çevrimi yok, toplamları birleştirme.|
|F10 Mükerrer işlem kısmen korunuyor|High P0 2–4|C/reader.py:63–86 tekil sipariş, C/costs.py:12–49 katalog ve gider kontrolleri. C/shopify.py:46–82 bitişik kalemlerde benzersiz satır kimliği yok.|Tekrar yüklenen satır COGS artırabilir → kaynak satır kimliğiyle tekilleştir, aynı SKU geçerli tekrarlanabildiği için kimlik yoksa uyar.|
|F11 Negatif katkı uygulanmış|Medium P1 1–2|C/engine.py:46–84, C/reader.py:36–60, C/shopify.py:93–97 zarar ve sıfır ayrılır, satış üstü iade sınırlı.|Ayrı döneme taşan düzeltme görünmez → sipariş dönemi ve olay dönemi ayrımını belirt, aşan düzeltmeyi inceleme kuyruğuna al.|
|F12 Yuvarlama tutarsız|Medium P1 1–2|C/reports.py:73–88 Fraction ve round, A/graphics.js:1 Intl, A/app.js:70–74 Number. C/reader.py:19–33 sınırı JS güvenli tam sayı ölçeğini aşabilir.|Aynı oran farklı görünebilir → para hesaplarını Python’da tut, ortak yuvarlanmış yüzde ve güvenli taşıma sınırı belirle.|
|F13 Mutabakat sınırlı|High P0 2–3|C/reconcile.py:29–110 alan ve toplama bağlı kontroller, A/engine.py:72–79 check yalnız base üzerinde.|Birbirini götüren satır hataları ve yanlış kampanya geçebilir → kontrol edilen alanları, kapsam dışını ve satır farklarını bildir.|
|F14 Tarih ve tazelik eksik|High P1 2–3|C/shopify.py:31–43 tarih yerel bileşeni, A/engine.py:48–53,80–86 son siparişten geriye pencere ve sıfır günler.|Eski veri güncel, eksik gün sıfır satış sanılabilir → mağaza saat dilimi, son başarılı yükleme ve bilinmeyen gün ayrımı.|

## Tekrarlanabilir sentetik kontroller

- P/examples/orders.csv ile altı siparişin 425 − 358 = 67 EUR katkısı, %15,76 oranı, iki zararın −20 EUR toplamı ve A-1006 başabaşı doğrulandı.
- C/shopify.py:85–107 build_orders için tek Purchase, EUR, subtotal 10000, product_cost 6000, diğer giderler ve kargo sıfır. refunded=refund=0, recovered_cost=6000 kabul edildi. Katkı 100 EUR. Geri kazanım yoksa 40 EUR olur. Bu 60 EUR fark koşullu risktir.
- Aynı girişte refunded=10000, refund=1, recovered_cost=0 ile net 99,99 EUR ve katkı 39,99 EUR çıktı. Aynı matrahta tam iadede beklenen 0 ve −60 EUR. Gerçek mağaza hatası kanıtlanmadı.
- 1/32 oranını yüzdeye çevirince C/reports.percentage(Fraction(25,8),'tr') %3,12 verdi. Node tr-TR iki basamak 3,13 verdi. Biçimleyici seviyesinde ölçüldü.
- Paylaşılan demo ekranında 18.556,49 − 7.119,56 = 11.436,93 EUR ve 7.119,56 / 43.471,17 ≈ %16,38 aritmetik olarak tutarlı. Reklam platformu veya müşteri defteri doğrulaması yapılmadı.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
