"""صفحه باشگاه مشتریان در پنل کاربر."""
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .models import Tier
from .services import get_account, point_value, points_per_toman


@require_GET
def loyalty_view(request):
    if not request.user.is_authenticated:
        from django.shortcuts import redirect

        return redirect("accounts:login")

    account = get_account(request.user)
    return render(request, "accounts/panel/loyalty.html", {
        "account": account,
        "transactions": account.transactions.select_related("order")[:40],
        "tiers": Tier.objects.order_by("min_spend"),
        "progress": account.progress_to_next_tier(),
        "point_value": point_value(request.user),
        "points_per": points_per_toman(),
    })
