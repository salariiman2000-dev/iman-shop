"""ویوهای محصولات: صفحه فروشگاه و جزئیات محصول."""

from django.db.models import F, Prefetch
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.models import RecentlyViewed
from core.utils.pagination import paginate

from .models import Product, ProductRelation
from .selectors import build_filters_context, filter_products

SORT_OPTIONS = {
    "newest": "جدیدترین", "cheapest": "ارزان‌ترین", "expensive": "گران‌ترین",
    "bestselling": "پرفروش‌ترین", "rating": "محبوب‌ترین",
}


@require_GET
def shop(request):
    """صفحه فروشگاه با فیلترهای پیشرفته."""
    products = filter_products(request)
    filters = build_filters_context(products)
    page_obj = paginate(request, products, per_page=24)

    return render(request, "products/shop.html", {
        "products": page_obj,
        "filters": filters,
        "sort_options": SORT_OPTIONS,
        "current_sort": request.GET.get("sort", "newest"),
        "query": request.GET.get("q", ""),
        "breadcrumbs": [{"title": "فروشگاه", "url": None}],
        "total_results": filters["total"],
    })


@require_GET
def product_detail(request, slug):
    """صفحه جزئیات محصول با گالری، تنوع، نظرات و پرسش‌وپاسخ."""
    product = get_object_or_404(
        Product.objects.select_related("brand", "category").prefetch_related(
            "tags",
            Prefetch("images"),
            Prefetch("attribute_values__attribute"),
            Prefetch("attribute_values__value"),
            Prefetch("variants__attribute_values__attribute"),
            Prefetch("variants__attribute_values__value"),
        ),
        slug=slug,
        is_active=True,
    )

    # ثبت بازدید
    Product.objects.filter(pk=product.pk).update(view_count=F("view_count") + 1)
    if request.user.is_authenticated:
        RecentlyViewed.record(request.user, product)

    # داده تنوع‌ها برای انتخاب پویا
    variants_payload = []
    axes: dict[int, dict] = {}
    for variant in product.variants.filter(is_active=True):
        attributes = {}
        for v in variant.attribute_values.select_related("attribute", "value"):
            attributes[str(v.attribute_id)] = v.value_id
            axis = axes.setdefault(v.attribute_id, {
                "id": v.attribute_id, "title": v.attribute.title,
                "unit": v.attribute.unit, "values": [],
            })
            if v.value_id not in [item["id"] for item in axis["values"]]:
                axis["values"].append({
                    "id": v.value_id, "label": v.value.value,
                    "color_hex": v.value.color_hex,
                })
        variants_payload.append({
            "id": variant.pk,
            "sku": variant.sku,
            "price": variant.price,
            "discount_price": variant.discount_price,
            "effective_price": variant.effective_price,
            "stock": variant.stock,
            "is_default": variant.is_default,
            "attributes": attributes,
        })
    variant_axes = [axes[key] for key in sorted(axes)]

    # نظرات و پرسش‌ها
    from reviews.models import Question, Review

    reviews = (
        Review.objects.filter(product=product, status=Review.STATUS_APPROVED)
        .select_related("user")
        .prefetch_related("attachments")
        .order_by("-created_at")
    )
    rating_distribution = product.rating_distribution
    questions = (
        Question.objects.filter(product=product, status=Question.STATUS_APPROVED)
        .prefetch_related("answers__user")
        .order_by("-created_at")
    )

    # محصولات مرتبط/مکمل/مشابه
    related = {}
    for kind, label in [
        (ProductRelation.KIND_RELATED, "related"),
        (ProductRelation.KIND_COMPLEMENTARY, "complementary"),
        (ProductRelation.KIND_SIMILAR, "similar"),
    ]:
        items = list(
            product.relations_from.filter(kind=kind)
            .select_related("related")
            .prefetch_related("related__images")[:8]
        )
        related[label] = [r.related for r in items if r.related.is_active]

    # آیا کاربر این محصول را خریده است؟ (نشان خرید واقعی)
    user_can_review = False
    if request.user.is_authenticated:
        user_can_review = request.user.orders.filter(
            status__in=["paid", "processing", "shipped", "delivered"],
            items__product=product,
        ).exists()

    has_reviewed = (
        request.user.is_authenticated
        and Review.objects.filter(product=product, user=request.user).exists()
    )

    context = {
        "product": product,
        "variants_json": variants_payload,
        "variant_axes_json": variant_axes,
        "specs": [
            {"title": av.attribute.title, "value": av.value.value, "unit": av.attribute.unit}
            for av in product.attribute_values.all() if av.attribute.show_in_specs
        ],
        "reviews": reviews[:20],
        "reviews_total": reviews.count(),
        "rating_distribution": rating_distribution,
        "questions": questions[:10],
        "user_can_review": user_can_review,
        "has_reviewed": has_reviewed,
        "related": related,
        "in_wishlist": (
            request.user.is_authenticated
            and request.user.wishlist.filter(product=product).exists()
        ),
        "now": timezone.now(),
        "breadcrumbs": product.breadcrumbs(),
    }
    return render(request, "products/detail.html", context)
