"""ویوهای پنل کاربر: کدهای تخفیف شخصی و کارت هدیه."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from core.ratelimit import rate_limit


@require_GET
def my_coupons(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    coupons = request.user.personal_coupons.order_by("-created_at")
    return render(request, "accounts/panel/coupons.html", {"coupons": coupons})


@rate_limit("gift_redeem", limit=5, seconds=600)
@require_POST
def redeem_gift_card(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    from .services import redeem_gift_card as redeem

    ok, message = redeem(request.user, request.POST.get("code", ""))
    (messages.success if ok else messages.error)(request, message)
    return redirect("panel:panel-coupons")
