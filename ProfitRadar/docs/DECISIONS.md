# Mimari kararlar

Tek geliştirici işletim kararı geçerlidir. Hedef platform kararları pilot kanıtına göre yeniden değerlendirilir.

| Karar | Gerekçe | Yeniden değerlendirme |
|---|---|---|
| 001 Ayrı platform ve modüler monolit | Ürün sınırları ve ortak işletim. Python hesapları küçük bağdaştırıcıyla yeniden kullanılır. | Bağımsız ölçek veya dağıtım gereği ölçülürse. |
| 002 Mevcut Aurora ve yerel tarayıcı pilotu | Tek geliştirici için mevcut sunum katmanları kullanılır. Türkçe, İngilizce ve Bulgarca mevcut desteği korunur. | Pilot kullanımında ölçülen bir arayüz ihtiyacı. |
| 003 PostgreSQL ve tenant sınırı | Birleşik anahtarlar, üyelik ve satır politikaları. | Çapraz erişim testleri ve işletim maliyeti. |
| 004 SupplierGuard isteğe bağlı veri kaynağı | Mevcut CSV sözleşmesi ve repodaki test verileriyle ProfitRadar bağımsız doğrulanabilir. | Yeni bir SupplierGuard çıktısıyla kabul testi veya sürüm değişikliği. |
| 005 Salt okunur ilk pilot | Finans doğruluğu ve kullanım değerini sınar. Fiyat yazımı için açık kullanıcı yetkisi gerekir. | Talep, onay ve mutabakat kanıtı. |
| 006 AI isteğe bağlı, fiyatlar hipotez | Hesap denetlenebilir kalır. İlk pilot maliyeti sınırlı. | Ölçülen fayda, destek maliyeti ve fiyat kanıtı. |
| 007 Tek geliştirici işletimi | ProfitRadar ana ürün. Doğrulama, bakım ve destek kapasitesi yol haritasını belirler. | Pilot süresi, destek yükü ve ödeme kanıtı. |

Açık kararlar barındırma, kimlik sağlayıcısı, saklama süresi ve ilk ücretli teklif. Sıradaki işler ve kabul ölçütleri için [ürün yol haritasına](PRODUCT_ROADMAP.md) bakın.
