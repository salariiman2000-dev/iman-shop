"""ویوهای عمومی core."""
from django.contrib.staticfiles import finders
from django.http import FileResponse


def favicon(request):
    """سرو کردن آیکون سایت از فایل‌های ایستا."""
    path = finders.find("img/favicon.png")
    if path:
        return FileResponse(open(path, "rb"), content_type="image/png")
    from django.http import Http404

    raise Http404
