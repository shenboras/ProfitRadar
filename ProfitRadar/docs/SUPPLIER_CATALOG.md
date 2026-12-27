# Onaylı maliyet ve tarihsel katalog

`recalculate_with_approval(service, actor, tenant, store, event_id, batch, revision_id=...)` onayı tenant kapsamından okur, finans batch’inin ayrı bir revizyonunu ve mevcut motorun raporlarını döndürür. Onaylı maliyetin yürürlük günü, mevcut maliyet aralığını ikiye böler. Önceki maliyet o güne kadar kullanılır. Yeni maliyet başlangıç günü dahil geçerlidir ve varsa sonraki planlı maliyette sona erer.

Aynı onay mevcut revizyona tekrar uygulanırsa aynı veri ve hesap döner. Aynı başlangıç günü ve tarihte kapsayıcı maliyet bulunmaması açık hatadır. Mağaza kapsamı doğrulanır. Geçerli tarih ve para birimi kuralları finans sözleşmesinden gelir.

Bu işlem önceki batch nesnesini ve saklı raporları değiştirmez. Çağıran taraf dönen revizyonu ayrı saklayabilir. Yerel SKU CSV’si ve masaüstü akışları kullanılmaya devam eder. Pilot entegrasyonu ortak JSON finans kataloğunda çalışır.
