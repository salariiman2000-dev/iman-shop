"""منطق تخفیف‌ها: اعتبارسنجی کد، استفاده و کارت هدیه."""
import logging

from django.db import transaction
from django.utils import timezone

from notifications.services import send_email

from .models import (
    Coupon,
    CouponRedemption,
    PersonalCoupon,
    generate_code,
)

logger = logging.getLogger("iman.discounts")


# ----------------------------------------------------------------------------
# کدهای عمومی
# ----------------------------------------------------------------------------
def validate_coupon(coupon: Coupon, user, cart_items) -> tuple[bool, str]:
    """اعتبارسنجی کامل کد تخفیف برای کاربر و سبد داده‌شده."""
    if not coupon.is_active:
        return False, "این کد تخفیف غیرفعال است."
    if not coupon.is_in_period:
        return False, "مهلت استفاده از این کد تخفیف گذشته است."
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        return False, "ظرفیت استفاده از این کد تکمیل شده است."

    if user:
        used = CouponRedemption.objects.filter(coupon=coupon, user=user).count()
        if used >= coupon.per_user_limit:
            return False, "شما قبلاً از این کد استفاده کرده‌اید."

        if coupon.first_purchase_only:
            from orders.models import Order

            has_purchase = Order.objects.filter(
                user=user, status__in=Order.PAID_STATUSES,
            ).exists()
            if has_purchase:
                return False, "این کد فقط برای اولین خرید قابل استفاده است."

    subtotal = sum(item.line_total for item in cart_items)
    if subtotal < coupon.min_order_amount:
        return False, f"حداقل مبلغ سفارش برای این کد {coupon.min_order_amount:,} تومان است."

    # محدودیت محصولات/دسته‌ها: حداقل یکی از اقلام سبد مشمول تخفیف باشد
    if coupon.products.exists() or coupon.categories.exists():
        allowed_products = set(coupon.products.values_list("pk", flat=True))
        category_ids = set()
        for cat in coupon.categories.all():
            category_ids.update(cat.get_descendants(include_self=True))
        eligible = any(
            item.product.pk in allowed_products
            or item.product.category_id in category_ids
            for item in cart_items
        )
        if not eligible:
            return False, "این کد تخفیف برای محصولات سبد شما قابل استفاده نیست."

    return True, ""


def find_coupon(code: str):
    """یافتن کد فعال؛ None اگر نبود."""
    code = (code or "").strip().upper()
    if not code:
        return None
    return Coupon.objects.filter(code=code).first()


def apply_coupon_to_cart(cart, code: str) -> tuple[bool, str]:
    """اعمال/برداشتن کد تخفیف روی سبد."""
    items = list(cart.items.select_related("product", "variant"))
    if not items:
        return False, "سبد خرید شما خالی است."

    if not code:
        if cart.coupon_id:
            cart.coupon = None
            cart.save(update_fields=["coupon"])
            return True, "کد تخفیف حذف شد."
        return False, "کد تخفیف را وارد کنید."

    coupon = find_coupon(code)
    if coupon is None:
        return False, "چنین کد تخفیفی وجود ندارد."

    ok, message = validate_coupon(coupon, cart.user, items)
    if not ok:
        return False, message

    cart.coupon = coupon
    cart.save(update_fields=["coupon"])
    return True, "کد تخفیف اعمال شد."


def redeem_coupon(coupon: Coupon, order) -> int:
    """ثبت استفاده از کد تخفیف هنگام ثبت سفارش؛ مبلغ تخفیف را برمی‌گرداند."""
    with transaction.atomic():
        redemption = CouponRedemption.objects.create(
            coupon=coupon, user=order.user, order=order,
            amount=coupon.discount_amount(order.subtotal),
        )
        Coupon.objects.filter(pk=coupon.pk).update(
            used_count=coupon.used_count + 1
        )
    logger.info("کد %s برای سفارش %s استفاده شد", coupon.code, order.number)
    return redemption.amount


# ----------------------------------------------------------------------------
# کدهای اختصاصی
# ----------------------------------------------------------------------------
def validate_personal_coupon(code: str, user, subtotal: int):
    pc = PersonalCoupon.objects.filter(code=(code or "").strip().upper()).first()
    if pc is None or pc.user_id != user.pk:
        return None, "کد تخفیف اختصاصی معتبر نیست."
    if not pc.is_usable:
        return None, "این کد تخفیف قبلاً استفاده شده یا منقضی شده است."
    if subtotal < pc.min_order_amount:
        return None, f"حداقل مبلغ سفارش برای این کد {pc.min_order_amount:,} تومان است."
    return pc, ""


def redeem_personal_coupon(pc: PersonalCoupon, order) -> int:
    with transaction.atomic():
        pc.used_at = timezone.now()
        pc.used_in = order
        pc.save(update_fields=["used_at", "used_in"])
    return pc.discount_amount(order.subtotal)


def create_welcome_coupon(user, percent: int = 10) -> PersonalCoupon:
    """هدیه خوش‌آمدگویی پس از تأیید ایمیل."""
    pc = PersonalCoupon.objects.create(
        user=user,
        code=generate_code("IMAN-"),
        kind=PersonalCoupon.KIND_PERCENT,
        value=percent,
        max_discount=500_000,
        valid_until=timezone.now() + timezone.timedelta(days=30),
        source=PersonalCoupon.SOURCE_WELCOME,
    )
    send_email(
        to=user.email,
        template="welcome_coupon",
        subject="هدیه خوش‌آمدگویی شما 🎁",
        context={"user": user, "coupon": pc},
        log_key=f"welcome_coupon:{user.pk}",
    )
    return pc


# ----------------------------------------------------------------------------
# کارت هدیه
# ----------------------------------------------------------------------------
def redeem_gift_card(user, code: str) -> tuple[bool, str]:
    """استفاده از کارت هدیه: اعتبار به کیف پول کاربر منتقل می‌شود."""
    from wallet.services import credit_wallet

    from .models import GiftCard

    gift = GiftCard.objects.filter(code=(code or "").strip().upper()).first()
    if gift is None:
        return False, "کارت هدیه یافت نشد."
    if not gift.is_usable:
        return False, "این کارت هدیه معتبر نیست."

    with transaction.atomic():
        gift.redeemed_by = user
        gift.redeemed_at = timezone.now()
        gift.save(update_fields=["redeemed_by", "redeemed_at"])
        credit_wallet(
            user=user, amount=gift.balance, kind="gift_card",
            description=f"استفاده از کارت هدیه {gift.code}",
        )

    send_email(
        to=user.email,
        template="gift_card_redeemed",
        subject="کارت هدیه شما فعال شد",
        context={"user": user, "gift": gift},
        log_key=f"gift_redeem:{user.pk}:{gift.pk}",
    )
    return True, f"اعتبار {gift.balance:,} تومانی کارت هدیه به کیف پول شما اضافه شد."
