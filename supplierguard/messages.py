"""Turkish user-facing texts."""
from supplierguard.errors import ErrorCode, SupplierGuardError

DESCRIPTION = "Tedarikçi maliyet değişimlerini ve ürün brüt marjı uyarılarını raporlar."
USAGE_PREFIX = "kullanım: "
OPTIONS_TITLE = "argümanlar"
HELP_HELP = "bu yardımı gösterir ve çıkar"
STORE_HELP = "mağaza varyantlarını içeren CSV"
PREVIOUS_HELP = "önceki tedarikçi maliyetlerini içeren CSV"
CURRENT_HELP = "güncel tedarikçi maliyetlerini içeren CSV"
OUTPUT_HELP = "yazılacak rapor (varsa başarıda değiştirilir)"
PREVIOUS_DATE_HELP = "önceki listenin geçerlilik tarihi; --current-date ile birlikte verilir"
CURRENT_DATE_HELP = "güncel listenin geçerlilik tarihi; önceki tarihten sonra olmalı"
COST_UP_HELP = "maliyet artışı uyarı eşiği, yüzde (varsayılan {default})"
LOW_MARGIN_HELP = "düşük marj uyarı eşiği, yüzde (varsayılan {default})"
MAPPING_HELP = "sütun eşleme dosyası; verilirse üç girdi de buna göre okunur"
UNLISTED_HELP = ("iki tedarikçi dosyasında da olmayan mağaza varyantlarını rapor dışında bırakır ve bu "
                 "dosyada listeler; yalnız --mapping ile")
OUTPUT_FORMAT_HELP = ("standard (varsayılan) veya excel-tr; excel-tr, Türkçe Excel için noktalı "
                      "virgül ve virgüllü ondalık kullanır")
FORMAT_METAVAR = "BİÇİM"
DATE_METAVAR = "YYYY-AA-GG"
PERCENT_METAVAR = "YÜZDE"

SUCCESS = ("Rapor yazıldı: {path}\n"
           "{total} varyant, {warned} varyantta uyarı var.\n"
           "Uyarı eşikleri: maliyet artışı en az %{cost_up}, ürün brüt marjı %{low_margin} "
           "altında.\n"
           "{period}\n"
           "margin_pct = ürün brüt marjı (%). Yalnız ürün maliyetini dikkate alır; kargo, "
           "ödeme komisyonu, reklam, vergi ve iadeler dahil değildir.")

# Window texts
WINDOW_TITLE = "SupplierGuard"
FORM_INTRO = "Dosyaları seçin ve Rapor oluştur düğmesine basın. Dosyalarınız değiştirilmez."
FORM_LABELS = {
    "store": "Mağaza ürünleri",
    "previous": "Önceki tedarikçi listesi",
    "current": "Güncel tedarikçi listesi",
    "mapping": "Sütun eşleme dosyası",
    "previous_date": "Önceki listenin tarihi",
    "current_date": "Güncel listenin tarihi",
    "cost_up": "Maliyet artışı uyarısı, en az %",
    "low_margin": "Düşük marj uyarısı, altında %",
    "excel": "Raporu Türkçe Excel'e uygun kaydet",
    "other_suppliers": "Mağazada başka tedarikçilerin ürünleri de var; onları ayrı dosyada listele",
}
DATE_COLUMN = "Geçerlilik tarihi (GG.AA.YYYY)"
CHOOSE_BUTTON = "Seç…"
CREATE_BUTTON = "Rapor oluştur"
SAVE_TITLE = "Raporu kaydet"
DEFAULT_REPORT_NAME = "rapor.csv"
CSV_FILES = "CSV dosyaları"
ALL_FILES = "Tüm dosyalar"
CONFIRM_OVERWRITE = "{name} zaten var. Üzerine yazılsın mı?"
TABLE_HEADINGS = ("Ürün kodu", "Satış fiyatı", "Eski maliyet", "Yeni maliyet", "Değişim", "Marj",
                  "Uyarı")
STATUS_LABELS = {
    "OK": "Yok",
    "COST_UP": "Maliyet arttı",
    "LOW_MARGIN": "Marj düşük",
    "COST_UP|LOW_MARGIN": "Maliyet arttı, marj düşük",
}
FORM_MISSING_FILES = "Şu dosyaları seçin: {names}."
FORM_NEEDS_MAPPING = "Başka tedarikçilerin ürünlerini ayırmak için şunu da seçin: {name}."
FORM_INVALID_DATE = "{name} GG.AA.YYYY biçiminde gerçek bir tarih olmalı. Örnek: 31.01.2026."
FORM_INVALID_PERCENT = {
    "cost_up": "{name}: 0,01 ile 999,99 arasında, en fazla iki ondalıklı bir sayı yazın.",
    "low_margin": "{name}: 0 ile 99,99 arasında, en fazla iki ondalıklı bir sayı yazın.",
}
FORM_SUCCESS = "{total} varyant, {warned} varyantta uyarı var. Rapor kaydedildi: {path}"
FORM_PERIOD_UNKNOWN = ("Dikkat: Tarih yazılmadığı için önceki ve güncel listenin sırası "
                       "doğrulanmadı.")
MARGIN_NOTE = ("Marj, ürün brüt marjıdır. Kargo, ödeme komisyonu, reklam, vergi ve iadeler dahil "
               "değildir.")

SKIPPED = ("Mağaza dosyasında eşlenen bütün sütunları boş olan {count} satır, eşleme dosyasındaki "
           "izinle atlandı.")
UNLISTED = ("İki tedarikçi dosyasında da olmadığı için rapora alınmayan varyant sayısı: {count}. "
            "Liste: {path}")
PERIOD = "Maliyet dönemi: önceki {previous}, güncel {current}."
PERIOD_UNKNOWN = ("Dikkat: Tarih verilmediği için önceki ve güncel dosyanın sırası doğrulanmadı. "
                  "Kontrol için --previous-date ve --current-date kullanın.")

MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.INVALID_ARGUMENTS:
        "Eksik, hatalı veya bilinmeyen argüman. --store, --previous, --current ve --output "
        "argümanlarının her birini dosya yoluyla verin. Yardım için --help kullanın.",
    ErrorCode.INVALID_DATE: "Tarih YYYY-AA-GG biçiminde gerçek bir tarih olmalı. Örnek: 2026-01-31.",
    ErrorCode.INCOMPLETE_DATES: 
        "Bu argüman eksik. İki tarih birlikte verilmeli; --mapping kullanılırken ikisi de zorunlu.",
    ErrorCode.DATE_ORDER:
        "Önceki listenin tarihi güncel listeninkinden eski olmalı. Dosyalar yer değiştirmiş "
        "olabilir.",
    ErrorCode.INVALID_COST_UP_PCT:
        "Eşik 0.01 ile 999.99 arasında, noktalı ve en fazla iki ondalıklı olmalı. "
        "Yüzde işareti yazmayın.",
    ErrorCode.INVALID_LOW_MARGIN_PCT:
        "Eşik 0 ile 99.99 arasında, noktalı ve en fazla iki ondalıklı olmalı. "
        "Yüzde işareti yazmayın.",
    ErrorCode.INVALID_OUTPUT_FORMAT: "Rapor biçimi standard veya excel-tr olmalı.",
    ErrorCode.OUTPUT_IS_INPUT: "Rapor yolu bir girdi dosyasını gösteriyor. Başka bir yol seçin.",
    ErrorCode.OUTPUTS_ARE_SAME: "Rapor ile dışarıda kalanlar listesi ayrı dosyalar olmalı.",
    ErrorCode.UNLISTED_NEEDS_MAPPING: "Bu argüman yalnız --mapping ile birlikte kullanılabilir.",
    ErrorCode.INPUT_ACCESS: "Girdi dosyası okunamadı. Yolu ve izinleri kontrol edin.",
    ErrorCode.OUTPUT_ACCESS:
        "Rapor yazılamadı. Klasörü, izinleri ve dosyanın başka programda açık olmadığını "
        "kontrol edin.",
    ErrorCode.INVALID_ENCODING: 
        "Dosya geçerli UTF-8 değil. Excel'de 'CSV UTF-8' türüyle yeniden kaydedin.",
    ErrorCode.EMPTY_FILE: "Dosya boş.",
    ErrorCode.INVALID_HEADER:
        "Sütun adları veya sırası beklenenden farklı ya da ayırıcı virgül değil.",
    ErrorCode.NO_DATA_ROWS: "Başlıktan sonra en az bir veri satırı olmalı.",
    ErrorCode.MALFORMED_CSV: "CSV biçimi bozuk. Tırnak işaretlerini kontrol edin.",
    ErrorCode.COLUMN_COUNT: "Satır boş, eksik veya fazla sütun içeriyor.",
    ErrorCode.INVALID_IDENTIFIER:
        "Kimlik ASCII harf veya rakamla başlamalı; devamında yalnız ASCII harf, rakam, nokta, "
        "alt çizgi veya tire olmalı.",
    ErrorCode.INVALID_UNIT: "Birim yalnız EA olabilir.",
    ErrorCode.INVALID_PACK_SIZE: "Paket adedi 1 ile 999999 arasında bir tam sayı olmalı.",
    ErrorCode.INVALID_CURRENCY: "Para birimi EUR, USD, TRY veya GBP olmalı.",
    ErrorCode.INVALID_AMOUNT:
        "Tutar pozitif, en fazla 10 tam ve 2 kesir basamaklı olmalı. Ondalık ayırıcı noktadır; "
        "eşlemede decimal_separator comma ise virgüldür. Binlik ayırıcı ve para simgesi yazmayın.",
    ErrorCode.SALE_ABOVE_REGULAR: "Kampanya fiyatı normal fiyatı aşamaz.",
    ErrorCode.MAPPING_UNKNOWN_FIELD:
        "Eşlemede bilinmeyen dosya veya alan adı. Dosya store ya da supplier olmalı.",
    ErrorCode.MAPPING_DUPLICATE_FIELD: "Aynı alan eşlemede birden fazla kez tanımlanmış.",
    ErrorCode.MAPPING_MISSING_FIELD: "Zorunlu alan eşlemede tanımlanmamış.",
    ErrorCode.MAPPING_SOURCE: "column veya value sütunlarından yalnız biri dolu olmalı.",
    ErrorCode.MAPPING_CONSTANT:
        "Bu alana sabit değer verilemez; dosyadaki bir sütundan okunmalı.",
    ErrorCode.MAPPING_SKIP_OPTION: "value yes veya no olmalı, column boş kalmalı.",
    ErrorCode.MAPPING_FORMAT_OPTION:
        "column boş kalmalı. value, delimiter için comma veya semicolon; decimal_separator için "
        "dot veya comma olmalı.",
    ErrorCode.MAPPING_PRICE_STYLE:
        "Ya regular_price ile sale_price ya da price ile compare_at_price kullanın; "
        "ikisini karıştırmayın.",
    ErrorCode.COLUMN_NOT_FOUND:
        "Eşlemede yazan sütun bu dosyada yok. Büyük küçük harf ve boşluklar aynı olmalı. "
        "Dosya noktalı virgülle ayrılmışsa eşlemede delimiter değeri semicolon olmalı.",
    ErrorCode.COLUMN_REPEATED: "Eşlemede yazan sütun bu dosyada birden fazla kez var.",
    ErrorCode.COMPARE_BELOW_PRICE:
        "İndirim öncesi fiyat güncel fiyattan düşük. İki sütun ters eşlenmiş olabilir.",
    ErrorCode.MIXED_STORES: "Dosya birden fazla mağaza içeriyor.",
    ErrorCode.DUPLICATE_KEY: "Mağaza, tedarikçi ve tedarikçi SKU anahtarı yineleniyor.",
    ErrorCode.DUPLICATE_VARIANT: "Varyant kimliği yineleniyor.",
    ErrorCode.MISSING_KEY: "İlgili kayıttaki mağaza, tedarikçi ve SKU anahtarı bu dosyada yok.",
    ErrorCode.UNKNOWN_KEY: "Mağaza, tedarikçi ve SKU anahtarı mağaza dosyasında yok.",
    ErrorCode.UNIT_MISMATCH: "Birim, mağaza dosyasındaki kayıttan farklı.",
    ErrorCode.PACK_MISMATCH: "Paket adedi, mağaza dosyasındaki kayıttan farklı.",
    ErrorCode.CURRENCY_MISMATCH: "Para birimi, mağaza dosyasındaki kayıttan farklı.",
    ErrorCode.MIXED_CURRENCIES: "Tek çalıştırmada yalnız bir para birimi kullanılabilir.",
    ErrorCode.INTERRUPTED: "İşlem kullanıcı tarafından durduruldu.",
    ErrorCode.INTERNAL_ERROR: "Beklenmeyen bir hata oluştu. İşlem tamamlanmadı.",
}


def format_error(error: SupplierGuardError) -> str:
    location = []
    if error.path is not None:
        location.append(f"dosya {error.path}")
    if error.line is not None:
        location.append(f"satır {error.line}")
    if error.field is not None:
        label = "argüman" if error.field.startswith("--") else "alan"
        location.append(f"{label} {error.field}")
    text = f"HATA [{error.code}]"
    if location:
        text += " " + ", ".join(location)
    text += f": {MESSAGES[error.code]}"
    if error.other_line is not None:
        other = f"{error.other_path}, " if error.other_path is not None else ""
        text += f" (İlgili kayıt: {other}satır {error.other_line})"
    return text
