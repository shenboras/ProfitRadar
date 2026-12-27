# Teknik denetim

## Kapsam ve veri akışı

Git main 7f5d2d0 içinde P altında 104, kardeş S altında 53 izlenen dosya sayıldı. P kökü /Users/bora/Documents/GitHub/NEXVORA_TRIO/ProfitRadar. Kullanıcı onayıyla ayrıca A incelendi. Desktop/Nexvora içindeki Aurora Elite ve ProfitRadar Concepts görsel prototip olarak ayrıldı. Üretilmiş build, dist, cache ve geçici günlükler kaynak sayılmadı. Dizin envanteri ve kritik yollar gözden geçirildi, her ikili dosyanın içeriği denetlenmedi.

- P/AGENTS.md, README.md, PLANS.md, RELEASE.md, pilot ve examples sözleşme, satış ve sentetik kontrolleri taşır. P/requirements-build.txt:1–3, requirements-export.txt:1–2, requirements-license.txt:1 Python, PyInstaller 6.21.0, openpyxl 3.1.5, reportlab 5.2.0 ve cryptography 51.0.1 bağımlılıklarını belirler. packaging_macos ve tools yayın araçlarıdır.
- C/gui.py:31–130,268–357 Tkinter masaüstü, C/__main__.py:1–40 CLI, C/reports.py:16–71 altı modun dosya sözlüğünü yönlendirir. inputs → reader veya shopify + costs → Order → summarize → products/ads → Results → document/export. C/i18n.py ve C/reports.py:73–122 sunumu ayırır. İş parçacığı GUI beklemesini azaltır.
- A/dashboard.html, layout.css, theme.css, graphics.js, app.js ve bridge.js doğrudan DOM ve SVG kullanır. A/Main.swift:44–46,105–119 WKWebView, A/windows/Host.cs:70–108 WebView2 ve Python alt süreci kullanır. React bileşeni, JSX/TSX, package.json, HTTP sunucusu, REST/OpenAPI veya mağaza ORM katmanı bulunmadı. React veya SaaS API kalitesi puanlanamaz.
- P/license_manager ve P/tools/sales.py yayıncı tarafındadır. Kalıcı SQLite satış defteri ile yerel CSV analizleri ayrı. Veri bütünlüğü için SECURITY_AUDIT.md. P/tests, A/test_package.py ve A/windows denetimleri için TEST_COVERAGE.md.
- S/supplierguard/models.py:8–12 bileşik tedarikçi anahtarı, S/supplierguard/calculation.py:17–73 Decimal ve eşikler kullanır. S/AGENTS.md:1–8 ayrı proje sınırı. Ürün entegrasyonu görünmedi.

## Gerçek yerel API

A/bridge.js:7–28, A/engine.py:22–99. Host üzerinden action, period, files ve isteğe bağlı stamp ile JSON istek gelir. status → pro,label. load → dönem, orders ve Pro için products,groups. Sipariş satırı sırasıyla kimlik, tarih, net, gider, katkı, iade ve reklam taşır. export ayrıca mode,format,destination, check ise control kullanır. Yanıt message veya hata metni olabilir. İptal ve dosya seçimi host katmanındadır. Sunucu kimliği, HTTP durum kodu veya sürümlü şema yoktur.

|ID|Önem / sıra / gün|Kanıt ve risk|Etki → öneri|
|---|---|---|---|
|T01|High P0 2–4|A/build.sh:3–18, A/windows/build.py:14–18,44–121 farklı ağaçlar, yerel yollar, önceki Build 4 çıktısı ve metin dönüşümü.|Git etiketi Aurora paketini tek başına yeniden üretmez → A kaynaklarını sürümle, ortak çekirdek revizyonunu ve varlık manifestini sabitle.|
|T02|High P0 1–3|A/engine.py:36–60 include_items=pro. EUR örneği Pro olunca fiyat sütununda durdu.|Yükseltme temel raporu engeller → yalnız ürün raporunda gereken alanı o raporda doğrula.|
|T03|Medium P1 2–4|A/engine.py:27–35,72–99 bilinmeyen action hesaplamaya düşebilir. A/app.js:59–75 konumsal indisler ve yeniden oran hesabı.|Şema kayması sessiz yanlış grafik üretebilir → izinli eylemler, version, isimli alanlar ve kararlı hata kodları ekle.|
|T04|Medium P1 2–3|A/bridge.js:7–23,51–54,81 busy isteği bırakıyor, resetSource önce görünümü değiştiriyor. A/Main.swift:105–119 çıktı sonuna dek bekler, A/windows/Host.cs:98–108 60 sn sınırı var.|Statik yarış ve donma riski → durum yenilemeyi düşük öncelikli yap, istek kimliği, iptal ve süre sınırı kullan.|
|T05|Medium P1 2–4|A/engine.py:33–70 her eylemde tam okuma, 10 bin sınırı okumadan sonra. A/app.js:70–80 filtre, sıralama ve satır çizimi. C/reports.py:52–71 bellek içi listeler.|Büyük dosyada yüksek gecikme olası → önce gerçek WebView gecikmesini ölç, erken sınır, sayfalama ve doğrulanmış oturum görüntüsü dene.|
|T06|Medium P2 2–3|C/gui.py:72–130,268–357 ve A/app.js:1–25,55–80 iki ayrı durum ve sunum akışı. A/bridge.js:30–44 smoke kodu, A/graphics.js:6–14 sabit false dalı.|Çift bakım ve zor hata ayıklama → tek pilot istemcisi seç, test girişini ayır, kullanılmayan çizim dalını kaldır.|
|T07|Medium P1 1–2|C/export.py:22–57 önce geçici dosyalar, sonra hedef bazında yayın.|İkinci hedefte hata olursa kısmi çıktı kalabilir → dosya bazında başarı bildirimi ve ikinci yazma hatası testi.|
|T08|Low P2 1|S/README.md:3–20 ile S/supplierguard/calculation.py:17–73 ve P/../.github/workflows/supplierguard.yml:22–44 farklı olgunluk izlenimi veriyor.|Ortaklık kapsamı yanlış anlaşılabilir → entegrasyon öncesi desteklenen veri sözleşmesini belgeleyin.|

Kritik yollarda hesap yerine daima başarılı sonuç veren bir sahte servis saptanmadı. A/bridge.js:20–23 ilk açılışta demo ister. Demo bir senkronizasyon kaynağı sayılmamalı. Yeniden yazım için teknik gerekçe bulunmadı.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
