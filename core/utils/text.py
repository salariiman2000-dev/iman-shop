"""ابزارهای متن فارسی: نرمال‌سازی، ارقام و اعداد."""

EN_DIGITS = "0123456789"
FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"

_FA_TO_EN = str.maketrans(FA_DIGITS + AR_DIGITS, EN_DIGITS * 2)
_EN_TO_FA = str.maketrans(EN_DIGITS, FA_DIGITS)

# یکسان‌سازی حروف عربی و فارسی
ARABIC_MAP = {
    "ي": "ی", "ك": "ک", "ۀ": "ه", "ة": "ه", "ؤ": "و", "إ": "ا", "أ": "ا",
    "ٱ": "ا", "ٳ": "ا", "ئ": "ی", "ب\u0654": "پ",
}

ZWNJ = "\u200c"
THIN_SPACE = "\u2009"


def to_english_digits(text: str) -> str:
    """تبدیل ارقام فارسی/عربی به انگلیسی."""
    return str(text).translate(_FA_TO_EN)


def to_persian_digits(text: str) -> str:
    """تبدیل ارقام انگلیسی به فارسی."""
    return str(text).translate(_EN_TO_FA)


def normalize_persian(text: str) -> str:
    """یکسان‌سازی حروف عربی با فارسی (ی، ک و ...) برای جستجو و مقایسه."""
    result = str(text)
    for src, dst in ARABIC_MAP.items():
        result = result.replace(src, dst)
    return result


def clean_search_text(text: str) -> str:
    """متن آماده جستجو: ارقام انگلیسی، حروف یکدست، بدون نیم‌فاصله اضافی."""
    result = normalize_persian(to_english_digits(str(text).strip()))
    # نیم‌فاصله برای مقایسه حذف می‌شود تا «کفش ورزشی» و «کفش‌ورزشی» یکسان باشند
    result = result.replace(ZWNJ, " ")
    return " ".join(result.split()).lower()


def format_price(value) -> str:
    """قالب‌بندی مبلغ با جداکننده هزارگان."""
    try:
        return f"{int(value):,}".replace(",", THIN_SPACE)
    except (TypeError, ValueError):
        return str(value)


def slugify_persian(text: str, fallback: str = "item") -> str:
    """اسلاگ امن با پشتیبانی از فارسی."""
    from django.utils.text import slugify

    result = slugify(normalize_persian(str(text)), allow_unicode=True)
    result = "-".join(part for part in result.split("-") if part)
    return result or fallback
