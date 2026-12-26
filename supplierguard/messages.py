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

SUCCESS = ("Rapor yazıldı: {path}\n"
           "{total} varyant, {warned} varyantta uyarı var.\n"
           "margin_pct = ürün brüt marjı (%). Yalnız ürün maliyetini dikkate alır; kargo, "
           "ödeme komisyonu, reklam, vergi ve iadeler dahil değildir.")

MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.INVALID_ARGUMENTS:
        "Eksik, hatalı veya bilinmeyen argüman. --store, --previous, --current ve --output "
        "argümanlarının her birini dosya yoluyla verin. Yardım için --help kullanın.",
    ErrorCode.OUTPUT_IS_INPUT: "Rapor yolu bir girdi dosyasını gösteriyor. Başka bir yol seçin.",
    ErrorCode.INPUT_ACCESS: "Girdi dosyası okunamadı. Yolu ve izinleri kontrol edin.",
    ErrorCode.OUTPUT_ACCESS:
        "Rapor yazılamadı. Klasörü, izinleri ve dosyanın başka programda açık olmadığını "
        "kontrol edin.",
    ErrorCode.INVALID_ENCODING: "Dosya geçerli UTF-8 değil.",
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
        "Tutar pozitif, noktalı ondalık, en fazla 10 tam ve 2 kesir basamaklı olmalı.",
    ErrorCode.SALE_ABOVE_REGULAR: "Kampanya fiyatı normal fiyatı aşamaz.",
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
        location.append(f"alan {error.field}")
    text = f"HATA [{error.code}]"
    if location:
        text += " " + ", ".join(location)
    text += f": {MESSAGES[error.code]}"
    if error.other_line is not None:
        other = f"{error.other_path}, " if error.other_path is not None else ""
        text += f" (İlgili kayıt: {other}satır {error.other_line})"
    return text
