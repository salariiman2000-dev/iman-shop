"""کنترل دسترسی پنل مدیریت بر پایه نقش‌ها (RBAC با گروه‌ها و مجوزهای Django)."""
from functools import wraps

from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect


def staff_required(view_func=None, perm: str | None = None):
    """دکوریتور دسترسی: فقط کارکنان؛ در صورت تعیین perm، بررسی مجوز مدل."""

    def decorator(func):
        @wraps(func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            if not request.user.is_active or not request.user.is_staff:
                return HttpResponseForbidden("دسترسی شما به پنل مدیریت مجاز نیست.")
            if perm and not request.user.has_perm(perm):
                raise PermissionDenied(f"مجوز لازم: {perm}")
            return func(request, *args, **kwargs)

        return wrapped

    if view_func is not None:
        return decorator(view_func)
    return decorator


class StaffRequiredMixin:
    """میکسین کلاس‌محور پنل."""

    perm: str | None = None

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        if not request.user.is_staff:
            return HttpResponseForbidden("دسترسی شما به پنل مدیریت مجاز نیست.")
        if self.perm and not request.user.has_perm(self.perm):
            raise PermissionDenied(f"مجوز لازم: {self.perm}")
        return super().dispatch(request, *args, **kwargs)


def get_client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")
