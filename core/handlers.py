"""هندلرهای خطای ۴۰۴ و ۵۰۰."""
import logging

from django.shortcuts import redirect, render

logger = logging.getLogger("iman")


def page_not_found(request, exception=None):
    """۴۰۴: ابتدا ریدایرکت‌های تعریف‌شده بررسی می‌شوند."""
    from seo.models import Redirect

    path = request.path
    redirect_obj = (
        Redirect.objects.filter(old_path=path, is_active=True).first()
    )
    if redirect_obj:
        redirect_obj.hits = (redirect_obj.hits or 0) + 1
        redirect_obj.save(update_fields=["hits"])
        return redirect(redirect_obj.new_path, permanent=redirect_obj.is_permanent)

    return render(request, "errors/404.html", status=404)


def server_error(request):
    logger.exception("خطای سرور در مسیر %s", request.path)
    return render(request, "errors/500.html", status=500)
