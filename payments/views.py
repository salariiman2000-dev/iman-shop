"""ویوهای پرداخت: بازگشت از درگاه زیبال و صفحه نتیجه."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from orders.models import Order

from .services import PaymentError, verify_gateway_payment


@require_GET
def zibal_callback(request):
    """بازگشت از درگاه — تأیید نهایی همیشه از سمت سرور انجام می‌شود."""
    track_id = request.GET.get("trackId") or request.GET.get("track_id")
    if not track_id:
        messages.error(request, "پارامترهای بازگشت از درگاه نامعتبر است.")
        return redirect("panel:panel")

    try:
        payment = verify_gateway_payment(track_id)
    except PaymentError as exc:
        messages.error(request, exc.message)
        return redirect("panel:panel")

    order = payment.order
    if order.user_id != request.user.pk:
        messages.info(request, "برای دیدن نتیجه پرداخت، با حساب خریدار وارد شوید.")
        return redirect("accounts:login")

    if payment.status == "success":
        return redirect("payments:result", number=order.number)
    # پرداخت ناموفق/لغوشده: سفارش در وضعیت انتظار پرداخت باقی می‌ماند
    return redirect("payments:result", number=order.number)


def payment_result(request, number: str):
    """صفحه نتیجه پرداخت سفارش."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    order = get_object_or_404(
        Order.objects.prefetch_related("items__product", "payments"),
        number=number, user=request.user,  # بررسی مالکیت سفارش
    )
    last_payment = order.payments.order_by("-created_at").first()
    return render(request, "payments/result.html", {
        "order": order,
        "payment": last_payment,
        "success": order.is_paid,
    })
