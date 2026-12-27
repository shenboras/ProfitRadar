# Kalıcı finans ve maliyet revizyonları

`FinanceRevisions` mevcut tenant pilotuyla aynı SQLite dosyasını kullanabilir. Yeni tablo ayrı kalır. Başlangıç batch kimliği rapor zincirini tanımlar. `start_series` orijinal katalog, siparişler, hesap çıktısı ve motor sürümünü revizyon 1 olarak kaydeder. Aynı girdi aynı kaydı getirir. Aynı kimlikle farklı içerik reddedilir.

`apply_approval` zincirin son revizyonunu yükler, onayı ve yürürlük gününü mevcut katalog uyarlayıcısıyla uygular, katalog ve raporu aynı işlemde kaydeder. Aynı tenant, mağaza ve zincirde aynı onay kimliği yalnız bir revizyon üretebilir. Daha önce kaydedilen revizyonlar yeniden hesaplanmadan okunur. Hata halinde yeni revizyon yazılmaz.

`list_revisions` ve `read_revision` mağaza üyeliği ister. Saklanan raporda tam sayı para değerleri ve para birimi bulunur. Erişim için güvenilir çağıran aktör kimliğini doğrulamalıdır. Pilot, veritabanı dosyası erişimini ve yedeğini operatöre bırakır.
