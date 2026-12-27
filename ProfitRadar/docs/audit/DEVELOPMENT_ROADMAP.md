# İki kişilik ekip için karar sıralaması

Bu bir geliştirme önerisidir. Denetim sırasında hiçbir iş uygulanmadı. Aşağıdaki eforlar ilgili bulguları gruplar ve ek süre olarak toplanmamalıdır. Bir kişi motor ve testleri, diğeri veri sözleşmesi, paket ve müşteri görüşmelerini üstlenebilir. İade ve lisans kontrolleri çapraz gözden geçirilmeli.

|Aşama|Önem / sıra / gün|Kanıt ve ticari risk|İş ve çıkış ölçütü|
|---|---|---|---|
|R1 Tek pilot sürümü|High P0 3–6|A/build.sh:3–18, A/engine.py:36–60, P/PLANS.md:3–13. Yükseltme kaybı ve yanlış vaat.|T01–02, K02. Tek platform, Türkçe ve EUR kapsamı. Aynı dosya iki planda açılmalı, fiyat eksikse yalnız ürün analizi açıklama vermeli. Temiz kopyadan paket üretilebilmeli.|
|R2 Finans güveni|High P0 9–16|C/shopify.py:46–107, C/costs.py:8–21, C/reconcile.py:29–110. Yanlış katkı ve geçmiş kayması.|F01, F04–06, F10, F13. Katalog sürümü ve kontrol kapsamı. Tam/kısmi iade, geri kazanım, tekrarlı satır ve vergi temeli için elle doğrulanmış sentetik matris. Açıklamasız farkta sonuç onaylanmamalı.|
|R3 Dağıtım ve satış provası|High P0 4–8|P/license_manager/gui.py:183–222, A/windows/verify.py:57–70. Satış sonrası destek ve kayıt kaybı.|Q01–04, S02, S05. Seçilen platformda temiz cihaz, geçici lisans, Excel/PDF, yedek ve dönüş. Satış tekrarında tek kayıt. Diğer platformu kapısı geçilene dek kapsam dışı tut.|
|R4 Bağımsız pilot|High P0 3–6|P/pilot/README.md:1–10. Dış değer bilinmiyor.|K01, K05. Üç bağımsız mağazayı hedefle. İki rapor dönemi boyunca hazırlık süresi, anlaşılmayan farklar, destek, alınan karar ve ödeme kaydı. Takvim mağazalara bağlı.|
|R5 Tekrar değeri|High P1 5–9|C/engine.py:46–84, A/engine.py:48–53. Statik rapor terk riski.|U02–03, A02–03. İki yükleme arasında yeni ve çözülen kayıpları göster. Aynı olay ikinci kez fayda sayılmamalı. En az bir düzeltme sonucu satıcıyla doğrulanmalı.|
|R6 Koşullu senkronizasyon|High P2 18–32|C/access.py:9–17, C/shopify.py:46–82. Hazırlık gideri kanıtlanmadan sürekli maliyet oluşur.|A04 ve S01. Yalnız R4 ödeme sinyali ve hazırlık engeli birlikte görülürse tek mağazada başla. Tekrar ve sırasız olay, erişim reddi, kopma, silme ve CSV toplam eşliği zorunlu.|

## Durma kuralları

R2 başarısızsa yeni grafik çalışmasını durdurun. R4’te güven sorunu baskınsa senkronizasyon yatırımı yerine mutabakatı düzeltin. İkinci kullanım ve ödeme sinyali yoksa WooCommerce, Telegram, çoklu mağaza, yapay zekâ ve abonelik otomasyonunu erteleyin. Öncelikli teslimat R1 ve R2 kapsamındaki güvenilir yerel pilot adayıdır.

## Rapor dizini

[Teknik](TECHNICAL_AUDIT.md) · [Ürün](PRODUCT_AUDIT.md) · [Finans](FINANCIAL_AUDIT.md) · [Güvenlik](SECURITY_AUDIT.md) · [Test](TEST_COVERAGE.md) · [Mimari](ARCHITECTURE.md) · [Ticari karar](COMMERCIAL_READINESS.md)

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
