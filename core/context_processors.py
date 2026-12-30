"""کانتکست processors سراسری: تنظیمات سایت، منوها، تعداد سبد."""
from django.core.cache import cache

MENU_CACHE_KEY = "iman:menu-categories"
MENU_CACHE_TTL = 300  # ۵ دقیقه


def site_context(request):
    """داده‌های مشترک همه قالب‌ها."""
    from categories.models import Category
    from core.models import SiteSetting

    categories = cache.get(MENU_CACHE_KEY)
    if categories is None:
        categories = list(
            Category.objects.filter(is_active=True, parent__isnull=True)
            .order_by("sort_order", "name")
            .prefetch_related("children")
        )
        cache.set(MENU_CACHE_KEY, categories, MENU_CACHE_TTL)

    cart_count = 0
    if request.path.startswith("/manage/") is False:
        try:
            from cart.utils import get_cart

            cart = get_cart(request)
            if cart:
                cart_count = cart.total_quantity
        except Exception:
            cart_count = 0

    return {
        "site": SiteSetting.get_settings(),
        "menu_categories": categories,
        "cart_count": cart_count,
    }
