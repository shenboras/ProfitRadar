# Ticari hazırlık kararı

**Karar** — Sentetik tanıtıma devam edilebilir. Kontrollü bağımsız pilot için önce veri güveni kapıları geçilmeli. Genel ücretli dağıtım ve sürekli SaaS için kanıt eksik. Windows çapraz derlemesi kurulum doğrulaması sağlamaz.

|ID|Önem / sıra / gün|Kanıt ve etkisi|Önerilen karar kapısı|
|---|---|---|---|
|K01|High P0 3–6|P/pilot/README.md:1–10 gerçek karşılaştırmayı açık bırakıyor. Kurucu geri bildirimi dış talebi ölçmez.|Üç bağımsız mağaza hedefle. İzinli anonim örnekler ve satıcının bağımsız toplamlarıyla açıklanamayan farkı sıfıra indir.|
|K02|High P0 1–2|P/PLANS.md:3–13 üç dil ve döviz ayrımı. A/engine.py:43–49,72–75 EUR ve tr. A/README.md:3–9 Mac lisans işlemi Build 4’e bağlı.|Yanlış özellik vaadi iade ve destek yükü yaratır → işletim sistemi ve sürüm bazında satış matrisi yayıma hazırla, karşılanmayan özelliği satma.|
|K03|High P0 2–4|P/PLANS.md:13–17 manuel yenileme, P/tools/sales.py:16–52 yayıncı işlemi. Otomatik tahsilat kanıtı yok.|Bağımsız sipariş referansı ile teklif, tahsilat teyidi, lisans teslimi, tekrar teslim, iade ve yenileme provası. S05 tamamlanmalı.|
|K04|High P0 2–5|P/tools/commercial.py:16–49, A/README.md:7–14 ve A/windows/verify.py:57–70 paket kanıtları farklı.|Temiz cihazda açılış, yerel imza uyarısı, aktivasyon, güncelleme ve geri dönüş kayıt altına alınmadan genel yayına çıkma.|
|K05|Medium P1 1–2|P/PLANS.md:5–13 yıllık 79 €, ilk 50 farklı ücretli müşteri ilk yıl 49 €, 14 gün deneme, 30 gün pilot.|İndirim ödeme isteğini maskeleyebilir → fiyatı sabit tutup teklif kabulü, destek dakikası ve yenileme niyetini ayrı izle.|
|K06|High P0 uzak veri 2–4|C/inputs.py:19–38 yerel dosya, C/license_store.py:14–64 yerel hak. Uzak veri saklama yaşam döngüsü doğrulanmadı.|Yeni hizmet müşteri güvenini etkiler → önce veri envanteri, asgari alanlar, saklama, silme, olay sorumlusu ve uzman incelemesi planı.|

## Birim ekonomi ve karar ölçütü

İlk 50 lisansın tümü kampanya koşullarında satılırsa 50 × 49 = 2.450 € brüt ilk yıl bedeli. Aynı adet tam fiyatta 3.950 €. Aradaki 1.500 € fırsat farkıdır. Bunlar gerçekleşmiş satış veya gelir tahmini değildir. Vergi, iade, ödeme gideri ve destek maliyeti bilinmiyor.

Müşteri başına kullanılabilir tutar = elde kalan tahsilat − edinme maliyeti − değişken servis gideri − destek saati × ekip saat maliyeti. Bu değer ölçülmeden sürekli bulut giderine girilmemeli. Önerilen asgari deney, üç dış pilotun ikisinin yardımsız ikinci raporu üretmesi ve en az birinin açıklanan fiyatla ödeme yapması. Bu küçük sinyal ölçeklenebilir pazar kanıtı sağlamaz. Başarısızlıkta itirazı veri hazırlığı, güven veya yetersiz fayda olarak sınıflandırın.

---
P = ProfitRadar/ (Git 7f5d2d0), C = P/profitradar/, A = /Users/bora/Desktop/Nexvora/AuroraDesktop/ (ayrı çalışma ağacı), S = P/../SupplierGuard/. Satırlar denetlenen kopyaya aittir. Efor iki kişilik ekip için toplam kişi-gün tahminidir, ortak işler toplanmaz. P0 ilgili yayın önkoşulu, P1 sonraki pilot, P2 talep sonrası, P3 ertele. Critical yayını durduran doğrudan kayıp, High önemli karar veya erişim riski, Medium sınırlı hata veya iş yükü, Low iyileştirme. Öneriler uygulanmadı.
