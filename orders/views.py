"""ویوهای تسویه حساب و ثبت سفارش."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.forms import AddressForm
from cart.models import Cart
from cart.services import get_or_create_cart
from core.ratelimit import rate_limit
from discounts.models import PersonalCoupon
from discounts.services import find_coupon, validate_coupon, validate_personal_coupon
from loyalty.services import get_account, max_redeem_points
from notifications.services import send_email
from wallet.services import get_account as get_wallet_account

from .models import Order
from .pricing import calculate_totals, estimate_cart
from .services import PlaceOrderError, place_order


def _require_verified_user(request):
    if not request.user.is_authenticated:
        messages.info(request, "برای تسویه حساب وارد شوید.")
        return False
    if not request.user.email_verified:
        messages.info(request, "برای خرید، ابتدا ایمیل خود را تأیید کنید.")
        return False
    return True


@require_http_methods(["GET", "POST"])
def checkout(request):
    """صفحه تسویه حساب: آدرس، ارسال، کد تخفیف، امتیاز، کیف پول."""
    if not _require_verified_user(request):
        return redirect("accounts:login")

    cart = get_or_create_cart(request)
    items = list(
        cart.items.select_related("product", "variant")
        .prefetch_related("product__images")
    )
    if not items:
        messages.info(request, "سبد خرید شما خالی است.")
        return redirect("cart:view")

    addresses = request.user.addresses.all()
    if request.method == "GET" and not addresses.exists():
        messages.info(request, "ابتدا یک آدرس برای ارسال سفارش اضافه کنید.")
        return redirect("panel:panel-address-add")

    selected_coupon = None
    personal_coupon = None
    error = None

    if request.method == "POST":
        address = addresses.filter(pk=request.POST.get("address_id")).first()
        if address is None:
            error = "آدرس ارسال را انتخاب کنید."
        else:
            shipping_method = (
                Order.SHIPPING_EXPRESS
                if request.POST.get("shipping_method") == "express"
                else Order.SHIPPING_NORMAL
            )
            use_points = request.POST.get("use_points") == "on"
            use_wallet = request.POST.get("use_wallet") == "on"
            note = request.POST.get("note", "")[:300]

            # کد تخفیف: عمومی یا اختصاصی
            code = (request.POST.get("coupon_code") or "").strip()
            if code:
                public_coupon = find_coupon(code)
                if public_coupon is not None:
                    ok, msg = validate_coupon(public_coupon, request.user, items)
                    if ok:
                        selected_coupon = public_coupon
                    else:
                        error = msg
                else:
                    subtotal = sum(item.line_total for item in items)
                    personal_coupon, msg = validate_personal_coupon(
                        code, request.user, subtotal
                    )
                    if personal_coupon is None:
                        error = msg or "کد تخفیف معتبر نیست."

            if error is None:
                try:
                    order = place_order(
                        user=request.user,
                        cart=cart,
                        address=address,
                        shipping_method=shipping_method,
                        note=note,
                        use_points=use_points,
                        use_wallet=use_wallet,
                        coupon=selected_coupon,
                        personal_coupon=personal_coupon,
                    )
                except PlaceOrderError as exc:
                    error = exc.message
                else:
                    return _redirect_after_place(request, order)

    # پیش‌نمایش مبالغ (برای GET یا پس از خطا)
    address_id = request.POST.get("address_id") or (
        addresses.filter(is_default=True).first() or (addresses.first() if addresses else None)
    )
    if address_id is not None and not hasattr(address_id, "pk"):
        address_id = addresses.filter(pk=address_id).first()
    shipping_method = (
        Order.SHIPPING_EXPRESS
        if request.POST.get("shipping_method") == "express"
        else Order.SHIPPING_NORMAL
    )
    totals = calculate_totals(
        items,
        coupon=selected_coupon or cart.coupon,
        user=request.user,
        shipping_method=shipping_method,
        use_points=request.POST.get("use_points") == "on",
        use_wallet=request.POST.get("use_wallet") == "on",
    )

    loyalty_account = get_account(request.user)
    wallet_account = get_wallet_account(request.user)
    context = {
        "cart": cart,
        "items": items,
        "addresses": addresses,
        "selected_address": address_id,
        "shipping_method": shipping_method,
        "totals": totals,
        "cart_coupon": cart.coupon,
        "loyalty_points": loyalty_account.points,
        "max_redeem_points": max_redeem_points(totals.subtotal, request.user),
        "wallet_balance": wallet_account.balance,
        "note": request.POST.get("note", ""),
        "coupon_code": request.POST.get("coupon_code", ""),
        "error": error,
    }
    return render(request, "orders/checkout.html", context)


def _redirect_after_place(request, order: Order):
    """پس از ثبت سفارش: پرداخت درگاه یا تکمیل مستقیم."""
    if order.payable_amount > 0:
        from payments.services import PaymentError, start_gateway_payment

        try:
            gateway_url = start_gateway_payment(order, request)
        except PaymentError as exc:
            messages.warning(
                request,
                f"سفارش شما ثبت شد اما اتصال به درگاه ممکن نشد: {exc.message} "
                "از پنل کاربری می‌توانید دوباره پرداخت را شروع کنید.",
            )
            return redirect("payments:result", number=order.number)
        return redirect(gateway_url)

    # کل مبلغ با کیف پول/امتیاز پرداخت شد
    from orders.services import complete_order

    complete_order(order)
    messages.success(request, "سفارش شما با کیف پول پرداخت و نهایی شد.")
    return redirect("payments:result", number=order.number)


@require_POST
@rate_limit("order_pay_retry", limit=5, seconds=300)
def order_pay(request, number: str):
    """شروع مجدد پرداخت سفارش در انتظار."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    order = get_object_or_404(Order, number=number, user=request.user)
    if order.status != Order.STATUS_PENDING_PAYMENT or order.payable_amount <= 0:
        return redirect("tracking:detail", number=order.number)

    from payments.services import PaymentError, start_gateway_payment

    try:
        gateway_url = start_gateway_payment(order, request)
    except PaymentError as exc:
        messages.error(request, exc.message)
        return redirect("tracking:detail", number=order.number)
    return redirect(gateway_url)


@require_GET
@rate_limit("order_track", limit=10, seconds=300)
def track_order(request):
    """پیگیری عمومی سفارش با شماره سفارش + ایمیل."""
    number = (request.GET.get("number") or "").strip().upper()
    email = (request.GET.get("email") or "").strip().lower()
    order = None
    not_found = False

    if number and email:
        order = (
            Order.objects.filter(number=number, user__email=email)
            .prefetch_related("items__product", "status_history")
            .first()
        )
        if order is None:
            not_found = True

    return render(request, "orders/track.html", {
        "order": order,
        "not_found": not_found,
        "number": number,
        "email": email,
    })
