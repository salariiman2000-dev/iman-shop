"""میدل‌ورهای پروژه."""
from django.utils import timezone


class LastActivityMiddleware:
    """به‌روزرسانی فعالیت آخرین نشست کاربر (برای مدیریت دستگاه‌ها).

    برای پرهیز از بار اضافی روی دیتابیس، حداکثر یک‌بار در دقیقه به‌روز می‌شود.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.session.session_key:
            try:
                from accounts.models import UserSession

                threshold = timezone.now() - timezone.timedelta(minutes=1)
                UserSession.objects.filter(
                    session_key=request.session.session_key,
                    last_activity__lt=threshold,
                ).update(last_activity=timezone.now())
            except Exception:
                pass
        return self.get_response(request)



class ProxyDebugMiddleware:
    """ثبت موقت اطلاعات تشخیص HTTPS پشت پراکسی."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        print(
            "PROXY_DEBUG:",
            {
                "path": request.path,
                "host": request.get_host(),
                "scheme": request.scheme,
                "is_secure": request.is_secure(),
                "x_forwarded_proto": request.META.get(
                    "HTTP_X_FORWARDED_PROTO"
                ),
            },
            flush=True,
        )
        return self.get_response(request)