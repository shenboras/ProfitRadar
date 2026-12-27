# Tenant izolasyonu ve CSV pilotu

Python servis arayüzü `profitradar.tenant_pilot.TenantPilot`. Ayrı bir SQLite dosyasıyla çalışır. Standart ProfitRadar CSV biçimini ve mevcut katkı motorunu kullanır. Her geçerli CSV bir tam rapor görüntüsüdür. Satır bazında birleştirme ve Shopify senkronizasyonu ayrı aşamalardır.

1. Güvenilir operatör `grant(actor, tenant, store)` ile üyelik verir.
2. Güvenilir çağıran, doğrulanmış aktör kimliğiyle `submit(actor, tenant, store, content)` çağırır. Aynı mağazada baytları aynı dosya önceki işi döndürür. Farklı tenant veya mağaza kendi işini alır.
3. `run(actor, tenant, store, job_id)` kuyruğa alınmış işi işler. Doğrulama hatası başarısız iş olarak kaydedilir. Süreç sonuç yazmadan kesilirse bekleyen iş yeniden çalıştırılabilir.
4. `report(actor, tenant, store)` yükleme sırasına göre en yeni başarılı raporu verir. Daha eski iş geç bitse bile yeni raporu değiştiremez. `job` ve `file` aynı erişim kontrolünü uygular.

Rapor tutarları para birimiyle birlikte tam sayı dizgesi taşır. Ham CSV ve sonuç SQLite içinde yereldir. Dosya erişimi ve saklama süresi operatör sorumluluğundadır. Bu aşama servis seviyesinde erişim testidir. Üretim kimlik sağlayıcısı, HTTP/React, PostgreSQL satır politikaları ve sürekli çalışan işçi sonraki platform dilimlerine aittir.

Test komutu `python -m unittest tests.test_tenant_pilot`.
