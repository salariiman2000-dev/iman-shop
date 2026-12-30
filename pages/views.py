"""ویوهای صفحات: صفحه اصلی (با صفحه‌ساز)، صفحات داخلی و صفحات ثابت."""
from django.core.cache import cache
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from .models import Banner, NavigationLink, Page, PageSection


def _render_page(request, page: Page):
    """رندر یک صفحه ساخته‌شده با صفحه‌ساز."""
    sections = page.sections.filter(is_active=True).select_related(
        "category"
    ).prefetch_related("products__images")

    # انتشار صفحات زمان‌بندی‌شده که موعدشان رسیده
    if page.status == Page.STATUS_SCHEDULED and page.publish_if_due():
        page.refresh_from_db()

    context = {
        "page": page,
        "sections": sections,
        "banners": _visible_banners(["home", "all"] if page.slug == "home" else ["all"]),
    }
    return render(request, "pages/page.html", context)


def _visible_banners(positions: list[str]):
    """بنرهای فعال برای موقعیت‌های داده‌شده (با کش کوتاه)."""
    cache_key = "iman:banners:" + ",".join(sorted(positions))
    banners = cache.get(cache_key)
    if banners is None:
        banners = [
            banner for banner in Banner.objects.filter(
                position__in=positions, is_active=True
            ).order_by("order", "id")
            if banner.is_visible
        ]
        cache.set(cache_key, banners, 120)
    return banners


@require_GET
def home(request):
    """صفحه اصلی — از صفحه‌ساز؛ در نبود آن، قالب پیش‌فرض."""
    page = Page.objects.published().filter(slug="home").first()
    if page is not None:
        return _render_page(request, page)

    # حالت پیش‌فرض پیش از ساخت صفحه اصلی در پنل مدیریت
    from products.models import Product

    return render(request, "pages/home_default.html", {
        "bestsellers": Product.objects.active().order_by("-sales_count")[:8],
        "newest": Product.objects.active().order_by("-created_at")[:8],
        "banners": _visible_banners(["home", "all"]),
    })


@require_GET
def page_view(request, slug):
    """صفحات اختصاصی ساخته‌شده با صفحه‌ساز (شامل Landing)."""
    page = get_object_or_404(
        Page.objects.prefetch_related("sections"), slug=slug,
    )
    if not page.is_published:
        from django.http import Http404

        raise Http404("این صفحه در دسترس نیست.")
    return _render_page(request, page)


# ----------------------------------------------------------------------------
# صفحات ثابت با قالب اختصاصی
# ----------------------------------------------------------------------------
@require_GET
def about(request):
    return render(request, "pages/about.html", {
        "breadcrumbs": [{"title": "درباره ما", "url": None}],
    })


@require_GET
def contact(request):
    return render(request, "pages/contact.html", {
        "breadcrumbs": [{"title": "تماس با ما", "url": None}],
    })


@require_GET
def developer(request):
    """صفحه معرفی برنامه‌نویس سایت."""
    return render(request, "pages/developer.html", {
        "breadcrumbs": [{"title": "برنامه‌نویس سایت", "url": None}],
    })
