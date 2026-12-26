# İş bölümü ve ürün sınırları

| Sorumlu | Ürün | İlk çıktı |
|---|---|---|
| Müstecep | ProfitRadar | Sipariş düzeyinde katkı hesabı |
| Sen | SupplierGuard | Varyant maliyeti değişimi ve kampanya marjı uyarıları |
| Birlikte | Veri sözleşmesi | Ortak alanların anlamı ve sürüm değişiklikleri |

Nexvora genel e-ticaret araçları geliştiriyor. Araçlar bağımsız kurulabilmeli. Sırada StockAlert, PriceSpy, ReturnAnalyzer, AdProfit, BulkEditor, BundleBuilder, OrderRouter ve MarginSimulator var. Bu aşamada diğer araçlara kod yazma.

Ortak kavramlar mağaza, sipariş, satır, varyant, tedarikçi, para birimi ve zaman damgası. SupplierGuard v0.1 sipariş okumaz. İki tedarikçi dosyasının zaman sırasını kullanıcı belirler. ProfitRadar'a otomatik maliyet aktarma yok. Gelecekte aktarım için geçerlilik tarihi, mağaza, varyant, tedarikçi, paket ve para birimini birlikte doğrulayacağız. Güncel maliyeti geçmiş siparişlere uygulamayacağız.

## Önerilen sıra

1. v0.1 için kesin eşleştirme, rapor ve hata testlerini tamamla. İlk incelemede örnek raporu birlikte kontrol edin.
2. v0.2 için satıcının anonimleştirilmiş gerçek dosya başlıklarını inceleyin. Alan eşleme, geçerlilik tarihi ve yapılandırılabilir eşikleri pilot ihtiyacına göre seçin.
3. Sonra Türkçe, İngilizce ve Bulgarca arayüzü planlayın. Pilot için 100 gerçek varyantı elle doğrulayın. Yanlış otomatik eşleşme hedefi sıfır. Belirsiz birim, paket ve para birimleri engellenmeli.
4. Pilot görüşmesinde son tedarikçi zammını nasıl fark ettiklerini, kontrolün kaç dakika sürdüğünü ve hangi uyarı üzerine fiyatı gözden geçireceklerini sorun. Ücretlendirme ve satış kararı pilot sonrasında.

## Gün sonu mesajı

- Bugün tamamladığım işler …
- Komutlar ve test sonuçları …
- Örnek raporda kontrol ettiğim satırlar …
- Engeller, ortak veri kararları ve yarınki ilk iş …
