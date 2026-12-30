"""محدودسازی نرخ درخواست بر پایه کش Django — بدون نیاز به سرویس بیرونی."""
import time

from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse

DEFAULT_LIMIT = 10
DEFAULT_SECONDS = 60


def _client_key(request) -> str:
    if request.user.is_authenticated:
        return f"user:{request.user.pk}"
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = (forwarded.split(",")[0].strip() if forwarded
          else request.META.get("REMOTE_ADDR", "unknown"))
    return f"ip:{ip}"


def rate_limit(group: str, limit: int = DEFAULT_LIMIT, seconds: int = DEFAULT_SECONDS):
    """دیکوریتور محدودسازی نرخ.

    نمونه:
        @rate_limit("login", limit=5, seconds=300)
        def login_view(request): ...
    """

    def decorator(view_func):
        def wrapped(request, *args, **kwargs):
            key = f"rl:{group}:{_client_key(request)}:{int(time.time() // seconds)}"
            try:
                current = cache.get_or_set(key, 0, timeout=seconds + 5)
                if int(current) >= limit:
                    return _too_many(request)
                cache.incr(key)
            except Exception:
                # اگر بک‌اند کش در دسترس نبود، درخواست را مسدود نمی‌کنیم
                pass
            return view_func(request, *args, **kwargs)

        wrapped.__name__ = view_func.__name__
        wrapped.__dict__.update(getattr(view_func, "__dict__", {}))
        return wrapped

    return decorator


def _too_many(request):
    if request.headers.get("x-requested-with") == "XMLHttpRequest" or (
        "application/json" in request.headers.get("accept", "")
    ):
        from django.http import JsonResponse

        return JsonResponse(
            {"ok": False, "error": "تعداد درخواست‌ها بیش از حد مجاز است. کمی بعد دوباره تلاش کنید."},
            status=429,
        )
    return HttpResponse(
        "تعداد درخواست‌ها بیش از حد مجاز است. لطفاً کمی بعد دوباره تلاش کنید.",
        status=429,
        content_type="text/plain; charset=utf-8",
    )
