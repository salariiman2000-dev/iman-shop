"""سلکتورهای محصول: فیلتر، مرتب‌سازی، شمارش نتایج (منطق خواندن داده)."""
from django.db.models import Count, F, Q, Value
from django.db.models.functions import Coalesce

from core.utils.text import clean_search_text, to_english_digits

from .models import Product

SORT_OPTIONS = {
    "newest": ("-created_at", "جدیدترین"),
    "cheapest": ("effective", "ارزان‌ترین"),
    "expensive": ("-effective", "گران‌ترین"),
    "bestselling": ("-sales_count", "پرفروش‌ترین"),
    "rating": ("-rating_avg", "محبوب‌ترین"),
}


def annotate_effective_price(qs):
    """قیمت مؤثر: قیمت با تخفیف یا قیمت عادی (برای فیلتر/مرتب‌سازی)."""
    from django.db.models import BigIntegerField

    return qs.annotate(
        effective=Coalesce(
            "discount_price", F("price"), Value(0),
            output_field=BigIntegerField(),
        )
    )


def filter_products(request, base_queryset=None, categories=None, brand=None):
    """اعمال فیلترهای GET روی لیست محصولات."""
    qs = (base_queryset or Product.objects.all()).active().with_related()

    if categories:
        qs = qs.filter(category_id__in=categories)
    if brand is not None:
        qs = qs.filter(brand=brand)

    # جستجو
    query = clean_search_text(request.GET.get("q", ""))
    if query:
        from search.services import apply_search_query

        qs = apply_search_query(qs, query)

    # برندها (چندگانه)
    brand_slugs = [s for s in request.GET.getlist("brand") if s]
    if brand_slugs:
        qs = qs.filter(brand__slug__in=brand_slugs)

    # ویژگی‌ها: attr_<id>=<value_id>,...
    for key, values in request.GET.lists():
        if key.startswith("attr_") and key[5:].isdigit():
            value_ids = [v for v in values if v.isdigit()]
            if value_ids:
                qs = qs.filter(
                    attribute_values__attribute_id=int(key[5:]),
                    attribute_values__value_id__in=value_ids,
                )

    # بازه قیمت
    try:
        pmin = int(to_english_digits(request.GET.get("min_price", "")).strip() or 0)
        qs = qs if pmin <= 0 else qs.filter(price__gte=pmin)
    except ValueError:
        pass
    try:
        pmax = int(to_english_digits(request.GET.get("max_price", "")).strip() or 0)
        qs = qs if pmax <= 0 else qs.filter(price__lte=pmax)
    except ValueError:
        pass

    # فقط موجود
    if request.GET.get("in_stock") in ("1", "on", "true"):
        qs = qs.in_stock()

    # حداقل امتیاز
    try:
        min_rating = float(request.GET.get("min_rating", "") or 0)
        if min_rating > 0:
            qs = qs.filter(rating_avg__gte=min_rating)
    except ValueError:
        pass

    # مرتب‌سازی
    sort_key = request.GET.get("sort", "newest")
    order_field = SORT_OPTIONS.get(sort_key, SORT_OPTIONS["newest"])[0]
    qs = annotate_effective_price(qs)
    return qs.order_by(order_field, "-id").distinct()


def build_filters_context(qs):
    """محاسبه فیلترهای در دسترس + شمارش نتایج هر فیلتر."""
    from brands.models import Brand
    from products.models import AttributeType, AttributeValue

    products = qs.distinct()

    brands = (
        Brand.objects.filter(products__in=products, is_active=True)
        .annotate(count=Count("products", filter=Q(products__in=products), distinct=True))
        .filter(count__gt=0).order_by("-count")
    )

    attr_types = AttributeType.objects.filter(use_in_filters=True).order_by("sort_order", "title")
    attr_stats = list(
        products.values("attribute_values__attribute", "attribute_values__value")
        .annotate(count=Count("id", distinct=True))
        .filter(attribute_values__attribute__isnull=False)
    )
    stats_map: dict[int, list] = {}
    for row in attr_stats:
        stats_map.setdefault(row["attribute_values__attribute"], []).append(
            (row["attribute_values__value"], row["count"])
        )

    attributes = []
    for attr in attr_types:
        entries = stats_map.get(attr.pk) or []
        if not entries:
            continue
        values = list(
            AttributeValue.objects.filter(
                pk__in=[v for v, _ in entries], type=attr
            ).order_by("id")
        )
        value_counts = {
            row["attribute_values__value"]: row["count"] for row in
            [r for r in attr_stats if r["attribute_values__attribute"] == attr.pk]
        }
        attributes.append({
            "type": attr,
            "values": [(v, value_counts.get(v.pk, 0)) for v in values],
        })

    price_rows = list(annotate_effective_price(products).values_list("effective", flat=True))
    price_min = min(price_rows) if price_rows else 0
    price_max = max(price_rows) if price_rows else 0

    return {
        "brands": list(brands),
        "attributes": attributes,
        "price_min": price_min,
        "price_max": price_max,
        "total": products.count(),
    }
