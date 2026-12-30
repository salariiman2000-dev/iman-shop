"""تگ‌های کمکی صفحات: بنرها و لینک‌های فوتر."""
from django import template

register = template.Library()


@register.inclusion_tag("pages/_banners.html", takes_context=True)
def banners(context, position: str = "all"):
    """نمایش بنرهای فعال یک موقعیت: {% banners 'home' %}"""
    from pages.models import Banner

    visible = [
        banner for banner in Banner.objects.filter(
            position__in=[position, "all"], is_active=True,
        ).order_by("order", "id")
        if banner.is_visible
    ]
    return {"banners": visible, "request": context.get("request")}


@register.inclusion_tag("pages/_footer_links.html")
def footer_links():
    """لینک‌های فوتر از مدیریت منوها."""
    from pages.models import NavigationLink, Page

    managed = list(
        NavigationLink.objects.filter(is_active=True, location="footer")
    )
    pages = [
        {"title": page.title, "url": page.get_absolute_url()}
        for page in Page.objects.published().filter(show_in_footer=True)
    ]
    return {"links": [*pages, *managed]}
