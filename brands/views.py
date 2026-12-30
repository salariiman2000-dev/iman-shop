"""ویوهای برندها."""
from django.shortcuts import get_object_or_404, render

from products.selectors import build_filters_context, filter_products

SORT_OPTIONS = {
    "newest": "جدیدترین", "cheapest": "ارزان‌ترین", "expensive": "گران‌ترین",
    "bestselling": "پرفروش‌ترین", "rating": "محبوب‌ترین",
}


def brand_list(request):
    from django.db.models import Count, Q

    from .models import Brand

    brands = Brand.objects.filter(is_active=True).annotate(
        products_count=Count("products", filter=Q(products__is_active=True))
    ).order_by("name")
    return render(request, "brands/list.html", {"brands": brands})


def brand_detail(request, slug):
    from .models import Brand

    brand = get_object_or_404(Brand, slug=slug, is_active=True)
    products = filter_products(request, base_queryset=None, brand=brand)
    return render(request, "brands/detail.html", {
        "brand": brand,
        "products": products,
        "filters": build_filters_context(products),
        "sort_options": SORT_OPTIONS,
        "current_sort": request.GET.get("sort", "newest"),
        "query": "",
        "total_results": products.count(),
        "breadcrumbs": [
            {"title": "برندها", "url": "/brand/"},
            {"title": brand.name, "url": None},
        ],
    })
