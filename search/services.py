"""سرویس جستجو: نرمال‌سازی، مترادف، تطبیق فازی، پیشنهاد و جستجوی تصویری."""
import difflib
import logging

from django.core.cache import cache
from django.db import connection
from django.db.models import Q, Value

from core.utils.images import dhash, hamming_distance, process_upload
from core.utils.text import clean_search_text

logger = logging.getLogger("iman.search")

from .models import SYNONYM_CACHE_KEY  # noqa: E402 — کلید کش مشترک

VOCAB_CACHE_KEY = "iman:search-vocab"


# ----------------------------------------------------------------------------
# پیش‌پردازش پرس‌وجو
# ----------------------------------------------------------------------------
def get_synonyms() -> dict[str, list[str]]:
    """مترادف‌های فعال (با کش)."""
    data = cache.get(SYNONYM_CACHE_KEY)
    if data is None:
        from .models import SearchSynonym

        data = {}
        for row in SearchSynonym.objects.all():
            data.setdefault(row.source, []).append(row.target)
        cache.set(SYNONYM_CACHE_KEY, data, 3600)
    return data


def expand_query(text: str) -> list[str]:
    """بسط پرس‌وجو با مترادف‌ها + یکسان‌سازی نیم‌فاصله."""
    from core.utils.text import normalize_persian

    base = clean_search_text(text)
    if not base:
        return []
    words = base.split()
    synonyms = get_synonyms()
    extras = set()
    for word in words:
        for target in synonyms.get(word, []):
            extras.add(clean_search_text(target))
        # مترادف معکوس
    for source, targets in synonyms.items():
        for target in targets:
            if clean_search_text(target) in words:
                extras.add(clean_search_text(source))
    return [base, *extras]


# ----------------------------------------------------------------------------
# اعمال جستجو روی کوئری‌ست محصول
# ----------------------------------------------------------------------------
def _token_filter(token: str) -> Q:
    return (
        Q(search_text__icontains=token)
        | Q(brand__name__icontains=token)
        | Q(tags__name__icontains=token)
        | Q(attribute_values__value__value__icontains=token)
    )


def _trigram_available() -> bool:
    """بررسی دسترسی به افزونه pg_trgm (فقط PostgreSQL)."""
    if connection.vendor != "postgresql":
        return False
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm' LIMIT 1")
        return cursor.fetchone() is not None


def apply_search_query(qs, text: str):
    """فیلتر جستجو + مرتب‌سازی بر اساس شباهت (در صورت وجود pg_trgm)."""
    variants = expand_query(text)
    if not variants:
        return qs

    base = variants[0]
    tokens = base.split()
    # عبارت کامل یا هر مترادف کامل
    query = _token_filter(base)
    for extra in variants[1:]:
        query |= _token_filter(extra)
    # اگر چند کلمه‌ای بود: حالت «همه کلمات» هم اضافه شود
    if len(tokens) > 1:
        all_tokens_query = Q()
        for token in tokens:
            all_tokens_query &= _token_filter(token)
        query |= all_tokens_query
    qs = qs.filter(query)

    try:
        if _trigram_available():
            from django.contrib.postgres.search import TrigramSimilarity
            from django.db.models import FloatField
            from django.db.models.functions import Greatest

            similarity = Greatest(
                TrigramSimilarity("search_text", variants[0]),
                TrigramSimilarity("brand__name", variants[0]),
                Value(0.0),
                output_field=FloatField(),
            )
            qs = qs.annotate(search_score=similarity).order_by(
                "-search_score", "-sales_count"
            )
    except Exception:
        logger.debug("trigram در دسترس نیست؛ مرتب‌سازی پیش‌فرض استفاده شد.")
    return qs.distinct()


# ----------------------------------------------------------------------------
# اصلاح غلط املایی
# ----------------------------------------------------------------------------
def _vocabulary() -> tuple[set, set]:
    """واژگان جستجو (با کش): کلمات و نام‌های کامل محصولات و برندها."""
    vocab = cache.get(VOCAB_CACHE_KEY)
    if vocab is None:
        from brands.models import Brand
        from products.models import Product

        words, full_names = set(), set()
        for name in Product.objects.filter(is_active=True).values_list("name", flat=True):
            normalized = clean_search_text(name)
            full_names.add(normalized)
            words.update(normalized.split())
        for name in Brand.objects.filter(is_active=True).values_list("name", flat=True):
            normalized = clean_search_text(name)
            full_names.add(normalized)
            words.update(normalized.split())
        vocab = (
            sorted(w for w in words if len(w) > 2),
            sorted(full_names),
        )
        cache.set(VOCAB_CACHE_KEY, vocab, 1800)
    return vocab


def suggest_correction(text: str) -> str:
    """پیشنهاد عبارت اصلاح‌شده با فاصله لِوِنشتاین (difflib) — بدون وابستگی به دیتابیس.

    ابتدا عبارت کامل با نام محصولات مقایسه می‌شود؛ سپس تک‌تک کلمات
    با آستانه سخت‌گیرانه و بعد آستانه شل‌تر اصلاح می‌شوند.
    """
    query = clean_search_text(text)
    if not query:
        return ""
    words, full_names = _vocabulary()

    # مرحله ۱: تطبیق عبارت کامل
    for cutoff in (0.75, 0.6):
        match = difflib.get_close_matches(query, full_names, n=1, cutoff=cutoff)
        if match:
            return match[0]

    # مرحله ۲: اصلاح کلمه‌به‌کلمه
    corrected = []
    for token in query.split():
        match = difflib.get_close_matches(token, words, n=1, cutoff=0.8)
        if not match:
            match = difflib.get_close_matches(token, words, n=1, cutoff=0.6)
        corrected.append(match[0] if match else token)
    return " ".join(corrected)


# ----------------------------------------------------------------------------
# جستجوی زنده (Live Search)
# ----------------------------------------------------------------------------
def suggest_products(text: str, limit: int = 6) -> list[dict]:
    """نتایج سریع برای نمایش هنگام تایپ."""
    from products.models import Product

    qs = apply_search_query(Product.objects.active().with_related(), text)
    results = []
    for product in qs[:limit]:
        image = product.primary_image
        results.append({
            "name": product.name,
            "url": product.get_absolute_url(),
            "price": product.effective_price,
            "has_discount": bool(product.discount_price),
            "old_price": product.price if product.discount_price else None,
            "image": image.thumbnail.url if image and image.thumbnail else (
                image.image.url if image else ""
            ),
            "in_stock": product.in_stock,
        })
    return results


def suggest_categories(text: str, limit: int = 3) -> list[dict]:
    from categories.models import Category

    normalized = clean_search_text(text)
    qs = Category.objects.filter(is_active=True, name__icontains=normalized)
    return [{"name": c.name, "url": c.get_absolute_url()} for c in qs[:limit]]


def suggest_brands(text: str, limit: int = 3) -> list[dict]:
    from brands.models import Brand

    normalized = clean_search_text(text)
    qs = Brand.objects.filter(is_active=True, name__icontains=normalized)
    return [{"name": b.name, "url": b.get_absolute_url()} for b in qs[:limit]]


# ----------------------------------------------------------------------------
# جستجوی تصویری (هش ادراکی dHash)
# ----------------------------------------------------------------------------
IMAGE_SEARCH_THRESHOLD = 12  # حداکثر فاصله همینگ برای «مشابه»


def search_by_image(uploaded_file) -> list[dict]:
    """یافتن محصولات با تصویر مشابه بر پایه هش ادراکی dHash.

    این روش تصاویر ورودی را با تصاویر محصولات مقایسه می‌کند و مشابه‌ترین‌ها را
    به ترتیب شباهت برمی‌گرداند. برای تصاویر با زاویه یا نور بسیار متفاوت دقت محدودی دارد.
    """
    from products.models import ProductImage

    try:
        img = process_upload(uploaded_file)
    except Exception:
        raise ValueError("فایل تصویر معتبر نیست.")

    target_hash = dhash(img)
    matches = []
    for image in ProductImage.objects.exclude(phash="").select_related("product"):
        distance = hamming_distance(target_hash, image.phash)
        if distance <= IMAGE_SEARCH_THRESHOLD:
            matches.append((distance, image))
    matches.sort(key=lambda item: item[0])

    products, seen = [], set()
    for distance, image in matches[:24]:
        product = image.product
        if product.pk in seen or not product.is_active:
            continue
        seen.add(product.pk)
        products.append({"product": product, "distance": distance})
    return products
