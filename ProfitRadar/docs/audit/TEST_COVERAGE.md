# Test ve derleme kanıtları

Çalışma dosyalarının geçici kopyaları, izole HOME, hazır sanal ortamlar ve sentetik örnekler kullanıldı. Python 3.14.3. Kalıcı ürün çıktısı yayımlanmadı. Süreler tek yerel koşuma aittir.

|Komut veya kontrol|Gözlem|
|---|---|
|P python -m unittest discover|100 test geçti, 4,331 sn|
|P python -m unittest tests.desktop tests.manager_desktop tests.manager_backup_mac|15 test geçti, 15,149 sn. İzole macOS arayüz ve DMG testleri dahil|
|P python -m profitradar examples/orders.csv ve python -m profitradar.pilot --demo|425/358/67 EUR, altı demo eşleşti|
|P python -m tools.benchmark|30 bin satır standart medyan 0,1528 sn, reklam 0,1813 sn. Her iki ayrı tracemalloc ölçümü 13,57 MiB|
|P python -m tools.benchmark --excel|3 bin satır medyan 0,4698 sn. P/tools/benchmark.py:12–54 ölçümleri RSS, WebView veya servis garantisi değildir.|
|P python -m tools.build_mac, tools.release_mac ve tools.check_pro_mac modülleri|1.0.0 Build 4 yerel imza ve paket kontrolleri geçti. Pro kontrolü geçici test anahtarıyla.|
|P bash license_manager/build.sh|Yerel derleme ve ZIP kontrolü geçti|
|A node --check ile app.js, bridge.js, graphics.js, windows/browser.cjs|Dördü geçti, yalnız sözdizimi|
|A swiftc -typecheck Main.swift ve bash -n ile A/build.sh, A/finish.sh, P/license_manager/build.sh|Tip ve kabuk sözdizimi kontrolleri geçti|
|A bash build.sh ardından bash finish.sh|İlk hazırlıkta geçici demo üst dizini eksikti. Dizin oluşturuldu, pilot ZIP’ten dört sentetik CSV özeti doğrulandı. Standart WKWebView dashboard OK.|
|A/windows python build.py|Önbellekle x64 çapraz derleme geçti, 26.693.120 bayt. Windows çalışma testi yapılmadı.|
|S python -m unittest discover -s tests, tests/acceptance.py, CLI örnek kıyası|İlk keşif sandbox içinde 134 çıkışla durdu. İzole GUI izniyle tekrar 145 test 1,030 sn, kabul 3 test 0,997 sn geçti. 100 varyant ve 80 uyarı beklenen çıktıyla cmp eşleşti. Bunlar ProfitRadar sayısına dahil değil.|

## Kanıt boşlukları

|ID|Önem / sıra / gün|Kanıt|Etki → öneri|
|---|---|---|---|
|Q01|High P0 1–2|P/../.github/workflows/supplierguard.yml:5–10,22–44 S kapsamlı. P/tests/desktop.py:49–129 ve P/tests/manager_backup_mac.py:1–30 varsayılan test*.py dışında.|Tek komut yeşilken masaüstü kırılabilir → ayrı P CI işinde keşif, GUI, DMG ve paket kontrollerini zorunlu yap.|
|Q02|High P0 2–4|P/tests/test_shopify.py:19–50, test_products.py:10–30, test_reconcile.py:15–37 gruplama, düzeltme, dağıtım ve farkları sınar. F05, F06, F12 örnekleri kabul edildi.|Yanlış katkı gözden kaçabilir → manuel hesaplanmış kalem, matrah, tam/kısmi dönüş, mükerrer satır ve yuvarlama matrisi ekle.|
|Q03|High P0 1–2|P/examples/shopify.csv:1–4 ve expenses.csv:1–4 kopyalarından #103 çıkarıldı. A/engine.py:36–60 load iki Standart satır döndürdü. P/tests/paid.py:29–38 active_license ile aynı giriş Lineitem price hatası verdi.|Pro geçiş kaybı → aynı dosyada Standart, Pro, süresi dolmuş lisans ve eksik fiyat testi.|
|Q04|High P0 genel yayın 2–4|A/test_package.py:10–20, A/README.md:10–14 ve A/windows/verify.py:57–70 yerel etkin hak veya QA dosyası ve kontrol CSV bekler.|Gerçek profil kullanılmadı. Bu uçtan uca senaryolar ve Windows tarayıcı akışı doğrulanmadı → geçici test yayıncılı paket ve temiz Windows VM üzerinde yükleme, aktivasyon, iptal, Excel/PDF ve kaldırma.|
|Q05|Medium P1 1–2|A/app.js:70–80, A/engine.py:43–53 ve P/tools/benchmark.py:12–54 farklı yolları ölçer.|Çekirdek medyanı etkileşim süresini vermez → 10.000 ve 10.001 sipariş, uzun SKU, farklı ekran ölçeği ve bekleyen istek sırasında iptal ölç.|
|Q06|Medium P2 1–2|P/requirements-test.txt:1, P/requirements-build.txt:1–3 ve izlenen proje envanterinde hazır coverage, ruff, mypy, tsc veya eslint iş akışı bulunmadı.|Dal kapsamı bilinmiyor → önce finans ve erişim dallarını ölç, sonrasında seçici statik kontrol ekle.|

Kapsam yüzdesi üretilmedi. Yeni bağımlılık kurulmadı. Gerçek müşteri doğruluğu, dağıtım imzası ve üretim yedek sağlığı bu sonuçlardan çıkarılamaz.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
