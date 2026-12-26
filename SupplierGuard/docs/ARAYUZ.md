# SupplierGuard penceresi • Kabul ölçütleri

Ürün sorumlusu basit bir arayüzü 26 Aralık 2026'da onayladı. AGENTS.md'deki "arayüz kapsam dışı" kuralının tek istisnası bu belgede tanımlanan yerel penceredir. Ağ, veritabanı, lisanslama, mağazaya yazma ve otomatik fiyat değişimi kapsam dışında kalır.

## Açma

- Windows: SupplierGuard.pyw dosyasına çift tıklanır.
- macOS: SupplierGuard.command dosyasına çift tıklanır.
- İkisinde de: `python3 -m supplierguard.gui` (Windows'ta `py -3 -m supplierguard.gui`).

Python 3.11 veya üzeri kurulu olmalı. Ek paket gerekmez; pencere Python'un tkinter kütüphanesini kullanır.

## Davranış

- Doğrulama, hesap ve yazım komut satırıyla aynı fonksiyondan geçer. Aynı girdiler aynı raporu bayt bayt üretir.
- Mağaza, önceki ve güncel tedarikçi dosyaları zorunlu. Eşleme dosyası seçilmezse docs/V01.md biçimi beklenir.
- Tarihler GG.AA.YYYY yazılır. Eşleme seçildiyse ikisi de zorunlu. Eşleme yoksa boş bırakılabilir ve sıranın doğrulanmadığı yazılır.
- Eşikler 5 ve 20 ile açılır. Virgüllü veya noktalı ondalık yazılabilir.
- Türkçe Excel biçimi başlangıçta seçilidir.
- Başka tedarikçilerin ürünleri yalnız ilgili kutu işaretlenirse ayrılır. Listenin adı, rapor adının sonuna -disarida-kalanlar eklenerek oluşur. Dosya zaten varsa üzerine yazmadan önce sorulur.
- Form hataları kayıt yeri sorulmadan önce gösterilir. Hata durumunda önceki sonuç tablosu silinir ve eski rapor korunur. Teknik ayrıntı gösterilmez.
- Tablo raporla aynı sırada ve aynı değerlerle gösterilir. Uyarılı satırlar renkli olur, uyarının adı ayrıca yazılır. Marjın ürün brüt marjı olduğu her sonuçta belirtilir.

## Bu sürümde yok

Python gerektirmeyen kurulum dosyası, eşlemeyi ekrandan hazırlama, seçimleri hatırlama, İngilizce ve Bulgarca.
