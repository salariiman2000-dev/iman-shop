"""منطق تجاری سفارش: ثبت، تکمیل، تغییر وضعیت و لغو."""
import logging

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from notifications.services import send_email
from products.models import Product, StockChange

from .models import Order, OrderItem, OrderStatusHistory
from .pricing import calculate_totals

logger = logging.getLogger("iman.orders")


class PlaceOrderError(Exception):
    """خطای قابل‌نمایش در ثبت سفارش."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@transaction.atomic
def place_order(*, user, cart, address, shipping_method: str, note: str = "",
                use_points: bool = False, use_wallet: bool = False,
                coupon=None, personal_coupon=None) -> Order:
    """ثبت سفارش از روی سبد خرید.

    - قیمت‌ها همه سمت سرور از دیتابیس محاسبه می‌شوند.
    - موجودی قفل و کسر می‌شود؛ در صورت مشکل کل تراکنش لغو می‌شود.
    """
    items = list(cart.items.select_related("product", "variant"))
    if not items:
        raise PlaceOrderError("سبد خرید شما خالی است.")

    # قفل ردیف‌های محصول/تنوع برای جلوگیری از فروش همزمان
    product_ids = [item.product_id for item in items]
    variant_ids = [item.variant_id for item in items if item.variant_id]
    locked_products = {
        p.pk: p for p in Product.objects.select_for_update().filter(pk__in=product_ids)
    }
    from products.models import ProductVariant

    locked_variants = {
        v.pk: v for v in ProductVariant.objects.select_for_update().filter(pk__in=variant_ids)
    }

    # بررسی نهایی موجودی با مقادیر قفل‌شده
    for item in items:
        stock = (locked_variants[item.variant_id].stock if item.variant_id
                else locked_products[item.product_id].stock)
        if stock < item.quantity:
            raise PlaceOrderError(
                f"موجودی «{item.product.name}» کافی نیست (موجودی فعلی: {stock} عدد)."
            )

    # اعتبارسنجی نهایی کد تخفیف
    if coupon is not None:
        from discounts.services import validate_coupon

        ok, message = validate_coupon(coupon, user, items)
        if not ok:
            raise PlaceOrderError(message)

    totals = calculate_totals(
        items,
        coupon=coupon,
        personal_coupon=personal_coupon,
        user=user,
        shipping_method=shipping_method,
        use_points=use_points,
        use_wallet=use_wallet,
    )

    order = Order.objects.create(
        user=user,
        receiver_name=address.receiver_name,
        receiver_phone=address.phone,
        province=address.province,
        city=address.city,
        postal_code=address.postal_code,
        address_line=address.line,
        shipping_method=shipping_method,
        subtotal=totals.subtotal,
        discount_amount=totals.discount_amount,
        points_used=totals.points_used,
        points_value=totals.points_value,
        tax_amount=totals.tax_amount,
        shipping_cost=totals.shipping_cost,
        total=totals.total,
        wallet_amount=totals.wallet_amount,
        payable_amount=totals.payable_amount,
        coupon=coupon,
        personal_coupon=personal_coupon,
        note=note,
    )

    # اقلام با Snapshot + کسر موجودی
    for item in items:
        product = locked_products[item.product_id]
        variant = locked_variants.get(item.variant_id) if item.variant_id else None
        OrderItem.objects.create(
            order=order,
            product=product,
            variant=variant,
            name=product.name,
            sku=variant.sku if variant else "",
            attributes=variant.attributes_display if variant else "",
            unit_price=item.unit_price,
            unit_price_before_discount=item.unit_price_before_discount,
            quantity=item.quantity,
            line_total=item.line_total,
        )
        if variant is not None:
            variant.stock -= item.quantity
            variant.save(update_fields=["stock"])
            StockChange.log(product=product, variant=variant, delta=-item.quantity,
                            reason="order", note=f"سفارش {order.number}")
        else:
            product.stock -= item.quantity
            product.save(update_fields=["stock"])
            StockChange.log(product=product, delta=-item.quantity,
                            reason="order", note=f"سفارش {order.number}")

    OrderStatusHistory.objects.create(
        order=order, from_status="", to_status=Order.STATUS_PENDING_PAYMENT,
        note="سفارش ثبت شد", by=user,
    )

    # سبد به سفارش تبدیل می‌شود (آیتم‌ها حذف و رها نمی‌شوند)
    cart.status = "converted"
    cart.save(update_fields=["status"])
    cart.items.all().delete()

    send_email(
        to=user.email,
        template="order_placed",
        subject=f"سفارش {order.number} ثبت شد",
        context={"user": user, "order": order},
        log_key=f"order_placed:{order.pk}",
    )
    logger.info("سفارش %s برای %s ثبت شد", order.number, user.email)
    return order


@transaction.atomic
def complete_order(order) -> None:
    """تکمیل سفارش پس از پرداخت موفق (درگاه یا کیف پول کامل)."""
    if order.status != Order.STATUS_PENDING_PAYMENT:
        return  # جلوگیری از ثبت پرداخت تکراری

    now = timezone.now()
    order.status = Order.STATUS_PAID
    order.paid_at = now
    order.save(update_fields=["status", "paid_at"])
    OrderStatusHistory.objects.create(
        order=order, from_status=Order.STATUS_PENDING_PAYMENT,
        to_status=Order.STATUS_PAID, note="پرداخت تأیید شد",
    )

    # برداشت کیف پول
    if order.wallet_amount > 0:
        from wallet.services import debit_wallet

        debit_wallet(
            user=order.user, amount=order.wallet_amount,
            description=f"پرداخت سفارش {order.number}", order=order,
        )

    # مصرف کد تخفیف
    if order.coupon_id:
        from discounts.services import redeem_coupon

        order.discount_amount = redeem_coupon(order.coupon, order)
        order.save(update_fields=["discount_amount"])
    if order.personal_coupon_id:
        from discounts.services import redeem_personal_coupon

        redeem_personal_coupon(order.personal_coupon, order)

    # امتیاز وفاداری
    from loyalty.services import earn_points

    earn_points(order.user, order)

    # شمارنده فروش محصولات
    for item in order.items.select_related("product"):
        Product.objects.filter(pk=item.product_id).update(
            sales_count=F("sales_count") + item.quantity
        )

    send_email(
        to=order.user.email,
        template="payment_success",
        subject=f"پرداخت سفارش {order.number} با موفقیت انجام شد",
        context={"user": order.user, "order": order},
        log_key=f"payment_success:{order.pk}",
    )
    logger.info("سفارش %s پرداخت و تکمیل شد", order.number)


def change_status(order, new_status: str, *, by=None, note: str = "",
                  notify: bool = True) -> Order:
    """تغییر وضعیت سفارش با ثبت تاریخچه و ایمیل به مشتری."""
    if new_status == order.status:
        return order

    with transaction.atomic():
        old_status = order.status
        order.status = new_status
        if new_status == Order.STATUS_CANCELED:
            order.canceled_at = timezone.now()
        order.save(update_fields=["status", "canceled_at"])
        OrderStatusHistory.objects.create(
            order=order, from_status=old_status, to_status=new_status,
            note=note, by=by,
        )

    if notify:
        send_email(
            to=order.user.email,
            template="order_status_changed",
            subject=f"وضعیت سفارش {order.number} بروزرسانی شد",
            context={"user": order.user, "order": order, "old_status": old_status,
                     "new_status": new_status},
            log_key=f"status:{order.pk}:{new_status}",
        )
    logger.info("وضعیت سفارش %s: %s → %s", order.number, old_status, new_status)
    return order


@transaction.atomic
def cancel_order(order, *, by, note: str = "") -> Order:
    """لغو سفارش با بازگشت موجودی، کیف پول و امتیازها."""
    if not order.can_user_cancel and by == order.user:
        raise PlaceOrderError("این سفارش در وضعیت فعلی قابل لغو نیست. با پشتیبانی تماس بگیرید.")
    if order.status in (Order.STATUS_CANCELED, Order.STATUS_REFUNDED):
        return order

    was_paid = order.is_paid

    # بازگشت موجودی انبار
    for item in order.items.select_related("product", "variant"):
        if item.variant_id:
            from products.models import ProductVariant

            ProductVariant.objects.filter(pk=item.variant_id).update(
                stock=F("stock") + item.quantity
            )
        else:
            Product.objects.filter(pk=item.product_id).update(
                stock=F("stock") + item.quantity
            )
        StockChange.log(
            product=item.product, variant=item.variant, delta=item.quantity,
            reason="cancel", note=f"لغو سفارش {order.number}", user=by,
        )

    # بازگشت امتیازهای استفاده‌شده و سلب امتیازهای کسب‌شده
    from loyalty.services import return_points

    return_points(order)

    change_status(order, Order.STATUS_CANCELED, by=by, note=note or "لغو سفارش")

    # بازپرداخت مبلغ پرداخت‌شده به کیف پول مشتری
    if was_paid:
        paid = order.payable_amount + order.wallet_amount
        from wallet.services import credit_wallet

        credit_wallet(
            user=order.user, amount=paid, kind="refund",
            description=f"بازپرداخت سفارش لغوشده {order.number}", order=order,
        )
        # ساخت رکورد بازپرداخت درگاه برای پیگیری ادمین
        from payments.models import Refund

        Refund.objects.create(
            payment=order.payments.filter(status="success").first(),
            order=order, amount=order.payable_amount,
            note="بازپرداخت به کیف پول مشتری (ساختار ثبت بازپرداخت درگاه)",
            status=Refund.STATUS_WALLET,
        )
    logger.info("سفارش %s توسط %s لغو شد", order.number, by)
    return order
