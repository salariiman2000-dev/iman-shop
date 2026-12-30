"""URLهای اصلی پروژه ایمان."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

import core.url_converters  # noqa: F401 — ثبت مبدل اسلاگ فارسی
from core import views as core_views
from seo import sitemaps as seo_sitemaps
from seo.views import robots_txt

handler404 = "core.handlers.page_not_found"
handler500 = "core.handlers.server_error"

SITEMAPS = {
    "products": seo_sitemaps.ProductSitemap,
    "categories": seo_sitemaps.CategorySitemap,
    "brands": seo_sitemaps.BrandSitemap,
    "blog": seo_sitemaps.BlogSitemap,
    "pages": seo_sitemaps.PageSitemap,
}

urlpatterns = [
    # صفحات و محتوا
    path("", include("pages.urls")),
    # فروشگاه
    path("", include("products.urls")),        # ‎/shop/‎ و ‎/product/<slug>/‎
    path("category/", include("categories.urls")),
    path("brand/", include("brands.urls")),
    path("search/", include("search.urls")),   # ‎/search/...‎
    path("review/", include("reviews.urls")),
    # حساب کاربری
    path("accounts/", include("accounts.urls")),
    # پنل کاربر (بخش‌های مشترک از سطح ریشه — ثبت namespace تو در تو در جنگو پشتیبانی نمی‌شود)
    path("panel/", include("accounts.panel_urls")),
    path("panel/orders/", include("orders.panel_urls")),
    path("panel/wallet/", include("wallet.panel_urls")),
    path("panel/loyalty/", include("loyalty.panel_urls")),
    path("panel/coupons/", include("discounts.panel_urls")),
    path("panel/tickets/", include("support.panel_urls")),
    # خرید
    path("cart/", include("cart.urls")),
    path("checkout/", include("orders.urls")),
    path("order/", include("orders.public_urls")),
    path("payment/", include("payments.urls")),
    # پشتیبانی
    path("support/", include("support.urls")),
    path("chat/", include("chat.urls")),
    # محتوا
    path("blog/", include("blog.urls")),
    path("", include("marketing.urls")),        # خبرنامه
    # پنل مدیریت اختصاصی
    path("manage/", include("dashboard.urls")),
    # سئو
    path("robots.txt", robots_txt, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS},
         name="django.contrib.sitemaps.views.sitemap"),
    path("favicon.ico", core_views.favicon, name="favicon"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
