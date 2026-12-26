# SupplierGuard çalışma kuralları

- Yalnız bu projede çalış. ProfitRadar'ın kodunu veya talimatlarını içe aktarma. README.md ve docs/V01.md kapsamı belirler. docs/EKIP.md sonraki aşamaları açıklar.
- İletişim ve kullanıcı hata mesajları Türkçe. Kod, tipler, kararlı hata kodları ve CSV alanları İngilizce. Metinleri hesaplama kodundan ayır.
- Python 3.11+ standart kütüphanesi. Windows ve macOS uyumlu pathlib, csv, decimal, argparse, unittest kullan. Küçük ve tip açıklamalı fonksiyonlar yaz. Hesaplama saf olsun. Para ve oranlarda float kullanma.
- Girdi dosyalarını asla değiştirme. Belirsiz eşleştirmeyi engelle. Tahmin, isim benzerliği, sessiz satır atlama, eksik maliyeti sıfır sayma yasak. Dosya hatasında eski raporu koru.
- Ağ, harici servis, veritabanı, arayüz, lisanslama, mağazaya yazma, otomatik fiyat değişimi kapsam dışı. Gerçek müşteri verisi ve gizli bilgiler kullanma.
- samples/ ve tests/acceptance.py bağımsız kabul malzemesidir. Değiştirme. Üretim kodu test dosyalarını okumamalı. Yeni birim testlerini tests/test_*.py olarak ekle. Her değişiklikte ilgili testleri çalıştır. Çalıştırmadığın kontrolleri geçti diye bildirme.
