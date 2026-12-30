"""بخش سفارش‌های پنل کاربر."""
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .models import Order

STATUS_FILTERS = [
    ("", "همه"),
    (Order.STATUS_PENDING_PAYMENT, "در انتظار پرداخت"),
    (Order.STATUS_PAID, "پرداخت‌شده"),
    (Order.STATUS_PROCESSING, "در حال آماده‌سازی"),
    (Order.STATUS_SHIPPED, "ارسال‌شده"),
    (Order.STATUS_DELIVERED, "تحویل‌شده"),
    (Order.STATUS_CANCELED, "لغوشده"),
]


@require_GET
def panel_orders(request):
    if not request.user.is_authenticated:
        from django.shortcuts import redirect

        return redirect("accounts:login")

    status = request.GET.get("status", "")
    orders = (
        request.user.orders.prefetch_related("items__product__images")
        .order_by("-created_at")
    )
    if status:
        orders = orders.filter(status=status)

    from core.utils.pagination import paginate

    page_obj = paginate(request, orders, per_page=10)
    return render(request, "accounts/panel/orders.html", {
        "orders": page_obj,
        "status_filters": STATUS_FILTERS,
        "current_status": status,
    })
