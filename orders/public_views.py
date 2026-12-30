"""جزئیات سفارش برای مشتری (با بررسی مالکیت)."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .models import Order
from .services import PlaceOrderError, cancel_order


@require_GET
def order_detail(request, number: str):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    order = get_object_or_404(
        Order.objects.prefetch_related(
            "items__product__images", "items__variant", "status_history", "payments",
        ),
        number=number,
        user=request.user,  # جلوگیری از دسترسی به سفارش دیگران
    )
    return render(request, "orders/detail.html", {"order": order})


@require_POST
def order_cancel(request, number: str):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    order = get_object_or_404(Order, number=number, user=request.user)
    try:
        cancel_order(order, by=request.user, note="لغو توسط مشتری")
    except PlaceOrderError as exc:
        messages.error(request, exc.message)
    else:
        messages.success(
            request,
            "سفارش شما لغو شد. مبلغ پرداخت‌شده (در صورت وجود) به کیف پول شما بازگشت.",
        )
    return redirect("tracking:detail", number=order.number)
