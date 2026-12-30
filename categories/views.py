"""ویوی دسته‌بندی."""
from django.shortcuts import get_object_or_404, render

from products.selectors import build_filters_context, filter_products

SORT_OPTIONS = {
    "newest": "جدیدترین", "cheapest": "ارزان‌ترین", "expensive": "گران‌ترین",
    "bestselling": "پرفروش‌ترین", "rating": "محبوب‌ترین",
}


def category_detail(request, slug):
    from .models import Category

    category = get_object_or_404(
        Category.objects.select_related("parent"), slug=slug, is_active=True
    )
    category_ids = category.get_descendants(include_self=True)

    products = filter_products(request, base_queryset=None, categories=category_ids)
    context = {
        "category": category,
        "products": products,
        "filters": build_filters_context(products),
        "sort_options": SORT_OPTIONS,
        "current_sort": request.GET.get("sort", "newest"),
        "query": "",
        "total_results": products.count(),
        "breadcrumbs": [
            {"title": "فروشگاه", "url": "/shop/"},
            *[{"title": c.name, "url": c.get_absolute_url()} for c in category.ancestors],
            {"title": category.name, "url": None},
        ],
    }
    return render(request, "products/shop.html", context)
