# ProfitRadar v0.9 pilot kılavuzu

**Durum:** Sentetik prova tamamlandı. Gerçek mağaza ile karşılaştırma ve katılımcı oturumları henüz yapılmadı. Otomatik testler ticari sürüm onayı vermez.

Derleme 3 ile gerçek kontrol dosyası, ürün katkısı, reklam analizi ve Excel/PDF için Pro gerekir. Oturumdan önce [30 günlük pilot lisansını](../PLANS.md) etkinleştirin. CLI üzerinden --demo sabit verilerle lisanssız çalışır.

## 1. Hazırlık

Bir ekip üyesi kontrol toplamlarını hazırlasın, diğeri karşılaştırmayı çalıştırsın. Aynı mağaza, dönem, saat dilimi, sipariş kapsamı ve para birimlerini kullanın. İptal, vergi ve iade kapsamını [veri sözleşmesiyle](../README.md) eşitleyin. Katılımcının onayını alın. Gerçek dosyaları proje dışında, mağaza sahibinin kontrolünde tutun. Shopify dosyasından gereksiz müşteri sütunlarını çıkarın. Gerekirse sipariş ve SKU kimliklerini tüm dosyalarda aynı şekilde takma kodlarla değiştirin.

Önerilen ilk turda standart CSV ve Shopify kullanan katılımcıları dahil edin. Üç dilin her birini o dili kullanan en az bir katılımcıyla sınayın. Bu hedefleri gerçek pilot başlamadan önce ekiple kesinleştirin.

## 2. Prova

ProfitRadar klasöründen çalıştırın.

```sh
.venv/bin/python -m profitradar.pilot --demo
.venv/bin/python -m profitradar.gui
```

Masaüstünde **Standart CSV → Örnek yükle → Mutabakat** yolunu izleyin. [Standart kontrol CSV'sini](../examples/control_standard.csv) seçin. Sonuç eşleşmelidir. Aynı raporda [Shopify kontrol CSV'sini](../examples/control_shopify.csv) seçin. Para birimi ve tutar farkları bildirilmelidir. Üst çubuktaki Mutabakat düğmesi hesaplama bitince görünür. Arayüz ilk sekiz farkı ve kalan fark sayısını gösterir. Tam liste terminalde görüntülenir.

## 3. Bağımsız kontrol dosyası

Her para birimi için bir satır yazın. Değerleri mağazanın bağımsız sipariş ve gider kayıtlarından hazırlayın. ProfitRadar çıktısını referans olarak kopyalamayın. UTF-8, virgül ayırıcı, nokta ondalık işareti ve ana para birimi kullanın.

```csv
currency,orders,net_sales,expenses,contribution,ads,product_cost
EUR,6,425,358,67,79,209
```

- orders pozitif benzersiz sipariş sayısıdır. Ürün adedi veya satır sayısı değildir.
- net_sales iadeden sonraki vergi hariç satış ve kargo geliridir. expenses reklam dahil tüm değişken giderlerdir.
- contribution = net_sales − expenses. Negatif olabilir. Tutarsız kontrol satırları reddedilir.
- ads yalnızca siparişlere ayrılan reklam tutarıdır.
- product_cost standart dosyada geri kazanılan stok düşüldükten sonraki ürün maliyetidir. Shopify'da adet × katalog maliyetinin geri kazanım öncesi toplamıdır. Shopify expenses yine geri kazanım sonrası maliyeti kullanır.

| Mod | Dış kontrol dosyasıyla karşılaştırılan değerler | Rapor içi ek kontrol |
| --- | --- | --- |
| Standart CSV | Altı sayısal alanın tamamı | — |
| Shopify ürün maliyeti | orders, product_cost | — |
| Shopify katkı | orders, net_sales, expenses, contribution, ads | — |
| Ürün katkısı | orders, net_sales, expenses, contribution | SKU satış, gider ve katkı toplamları |
| Her iki reklam modu | orders, net_sales, expenses, contribution, ads | Reklam özeti ile kanal ve kampanya gruplarının toplamları |

Tüm modlarda para birimi kümeleri de karşılaştırılır. Fark = rapor − referans. Rapor içi farkta referans sipariş özetidir. Tolerans sıfırdır. Bir modun eşleşmesi yalnızca o satırdaki alanları kapsar. Toplamlar aynı olsa bile birbirini götüren satır hataları veya yanlış kampanya atamaları bulunabilir.

## 4. Yerel mağaza kontrolü

Aşağıdaki örneklerde dosyalar kullanıcının ev klasöründeki ProfitRadarPilot dizininde bulunur. Yolları yerel dosyalara uyarlayın. Her koşuda yeni çıktı adı seçin.

```sh
D="$HOME/ProfitRadarPilot"
.venv/bin/python -m profitradar.pilot --standard "$D/orders.csv" \
  --controls "$D/control_standard.csv" --json "$D/standard-01.json"

.venv/bin/python -m profitradar.pilot --shopify "$D/products.csv" \
  --sku-costs "$D/sku_costs.csv" --expenses "$D/expenses.csv" \
  --campaigns "$D/campaigns.csv" --controls "$D/control_shopify.csv" \
  --json "$D/shopify-01.json"
```

Standart koşu iki, Shopify koşusu dört modu sınar. Shopify pilotunda ürün raporu da çalıştığı için Lineitem price zorunludur. Sadece bu koşul için fiyat uydurmayın. Fiyat yoksa masaüstünden mevcut modları ayrı ayrı kontrol edip eksik kapsamı kaydedin. Her iki koşuda kampanyalar isteğe bağlıdır. Eşleştirme yoksa kampanya bazlı doğrulamayı yapılmadı olarak kaydedin.

Çıkış kodları: 0 eşleşme, 1 veri veya kayıt hatası, 2 komut hatası, 3 fark. Hata alırsanız önceki satırlardaki başarılı kontrolleri tam pilot sonucu saymayın. Girdiyi inceleyip yeni kayıt adıyla tekrar çalıştırın.

JSON yalnızca sürüm, UTC zamanı, demo/yerel seçimi, kampanya dosyası kullanımı, modlar, süreler, eşleşme durumu ve farkların para birimi/alan bilgisini taşır. Yerel seçimi verinin gerçek mağazadan geldiğini kanıtlamaz. JSON mevcut dosyanın üzerine yazmaz. Terminal, hata mesajları ve dışa aktarılan raporlar tanımlayıcı veya tutar içerebilir. Paylaşmadan önce denetleyin. Otomatik veri gönderimi yoktur.

## 5. Katılımcı oturumu

[Oturum formunu](oturum.md) proje dışına kopyalayın. Katılımcıya önce yalnızca görevi verin. Yardım ihtiyacını, süreyi ve beklenen ile gerçekleşen sonucu kaydedin.

1. Doğru raporu seçip içe aktarın. Hatalı bir dosyada mesajı okuyup sorunu düzeltin.
2. Para birimini değiştirin. Tam iade, çok ürün, zarar ve başabaş örneklerini kaynak kayıtlarla ayrı ayrı izleyin. Bulunmayan senaryoyu sentetik örnekte deneyip bunu belirtin.
3. Mutabakatı çalıştırın. Bir kontrol kopyasında ads değerini bir kuruş değiştirin. İlgili modda farkı bulun ve orijinal dosyayla tekrar deneyin.
4. En yüksek katkılı SKU'yu ve reklam sonrası zararlı kampanyayı belirleyin. Tahmini dağıtımın ve ROAS'ın sınırlarını katılımcının açıklamasını isteyin.
5. Rapor dilini değiştirin. Excel ve PDF'yi kaydedip kullanıcının kendi görüntüleyicisinde açın. Para birimlerini, karakterleri ve toplamları kontrol edin.
6. Standart kullanımın lisanssız çalıştığını doğrulayın. Ayrı pilot lisansı sağlandıysa etkinleştirme ve isimli çıktı görevlerini de uygulayın. Gerçek lisans dosyasını veya özel anahtarı oturum kaydına eklemeyin.

## 6. Karar ve geri dönüş

Önerilen kabul ölçütleri: Tüm hedef para birimleri ve bağımsız toplamlar eşleşmeli. Seçilen siparişlerde açıklanamayan tutar farkı kalmamalı. Her hedef dilde içe aktarma, farkı anlama ve çıktı alma görevleri tamamlanmalı. Engelleyici veya yüksek öncelikli açık hata kalmamalı. Denenmeyen görevler ayrıca onaylanmadan başarılı sayılmamalı.

Veri kaybı, yanlış finansal sonuç, beklenmeyen veri paylaşımı veya yetki sorunu görülürse pilotu durdurun. Kaynakları değiştirmeyin. Etkilenen raporları kullanımdan kaldırın ve doğrulanmış önceki iş akışına dönün. Kimliksiz bir hata kaydı oluşturun. Düzeltmeyi sentetik örnek, regresyon testleri ve aynı yerel kontrol setiyle doğrulayın. Ticari sürüm kararını iki ekip üyesi birlikte kaydetsin. Oturum sonunda yerel raporların saklama veya silme kararını mağaza sahibiyle uygulayın.
