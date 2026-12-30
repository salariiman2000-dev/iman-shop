"""ویوهای سئو: robots.txt"""
from django.conf import settings
from django.http import HttpResponse


def robots_txt(request):
    """تولید robots.txt بر اساس حالت سایت."""
    if settings.DEBUG:
        disallow_all = "Disallow: /\n"
    else:
        disallow_all = ""
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /manage/",
        "Disallow: /panel/",
        "Disallow: /cart/",
        "Disallow: /checkout/",
        "Disallow: /search/image/",
        "Disallow: /support/chat/",
        disallow_all,
        f"Sitemap: {settings.SITE_URL}/sitemap.xml",
    ]
    content = "\n".join(line for line in lines if line)
    return HttpResponse(content + "\n", content_type="text/plain; charset=utf-8")
