"""ویوهای جستجو: صفحه نتایج، پیشنهاد زنده، جستجوی تصویری."""
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from core.ratelimit import rate_limit
from core.utils.pagination import paginate
from core.utils.text import clean_search_text
from core.utils.validators import image_extension_validator, MaxImageSizeValidator
from products.selectors import build_filters_context, filter_products

from .models import SearchQueryLog
from .services import (
    suggest_brands,
    suggest_categories,
    suggest_correction,
    suggest_products,
)

SORT_OPTIONS = {
    "newest": "جدیدترین", "cheapest": "ارزان‌ترین", "expensive": "گران‌ترین",
    "bestselling": "پرفروش‌ترین", "rating": "محبوب‌ترین",
}


def _log_search(request, query: str, count: int):
    if not query:
        return
    SearchQueryLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        session_key=request.session.session_key or "",
        query=query[:200],
        results_count=count,
    )


@require_GET
def search(request):
    """صفحه نتایج جستجو با فیلترهای کامل."""
    raw_query = request.GET.get("q", "")
    query = clean_search_text(raw_query)

    products = filter_products(request)  # q داخل آن اعمال می‌شود
    filters = build_filters_context(products)
    page_obj = paginate(request, products, per_page=24)
    _log_search(request, raw_query, filters["total"])

    corrected = ""
    if query and filters["total"] == 0:
        corrected = suggest_correction(raw_query)
        if clean_search_text(corrected) == query:
            corrected = ""

    recent = []
    if request.user.is_authenticated:
        recent = list(
            request.user.search_logs.values_list("query", flat=True)
            .distinct()[:8]
        )

    return render(request, "search/search.html", {
        "query": raw_query,
        "products": page_obj,
        "filters": filters,
        "sort_options": SORT_OPTIONS,
        "current_sort": request.GET.get("sort", "newest"),
        "total_results": filters["total"],
        "corrected": corrected,
        "recent_searches": recent,
        "breadcrumbs": [
            {"title": "جستجو", "url": None},
        ],
    })


@rate_limit("suggest", limit=60, seconds=60)
@require_GET
def api_suggest(request):
    """پیشنهاد زنده هنگام تایپ (Live Search)."""
    from django.conf import settings

    query = clean_search_text(request.GET.get("q", ""))
    if len(query) < 2:
        return JsonResponse({"ok": True, "products": [], "categories": [],
                             "brands": [], "correction": ""})

    products = suggest_products(query, settings.SEARCH_SUGGEST_LIMIT)
    return JsonResponse({
        "ok": True,
        "products": products,
        "categories": suggest_categories(query),
        "brands": suggest_brands(query),
        "correction": "" if products else suggest_correction(request.GET.get("q", "")),
    })


def image_search(request):
    """جستجو با تصویر: آپلود تصویر و یافتن محصولات مشابه."""
    results, error, uploaded = [], "", False
    if request.method == "POST":
        from .services import search_by_image
        from django.core.exceptions import ValidationError

        file = request.FILES.get("image")
        if not file:
            error = "یک تصویر انتخاب کنید."
        else:
            try:
                image_extension_validator(file)
                MaxImageSizeValidator(max_mb=8)(file)
            except ValidationError as err:
                error = str(err.messages[0])
            else:
                try:
                    results = search_by_image(file)
                    uploaded = True
                    if not results:
                        error = "محصول مشابهی برای این تصویر یافت نشد."
                except ValueError as err:
                    error = str(err)

    return render(request, "search/image_search.html", {
        "results": results,
        "error": error if request.method == "POST" else "",
        "uploaded": uploaded,
        "breadcrumbs": [{"title": "جستجوی تصویری", "url": None}],
    })


@require_POST
def clear_history(request):
    """پاک کردن تاریخچه جستجوی کاربر."""
    if request.user.is_authenticated:
        request.user.search_logs.all().delete()
    return JsonResponse({"ok": True})
