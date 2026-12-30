"""محاسبات مالی سفارش — تنها منبع حقیقت قیمت (Server-side فقط)."""
from dataclasses import dataclass

from core.models import SiteSetting


@dataclass
class Totals:
    """خروجی استاندارد محاسبات مالی."""
    subtotal: int = 0
    discount_amount: int = 0
    points_used: int = 0
    points_value: int = 0
    tax_amount: int = 0
    shipping_cost: int = 0
    total: int = 0
    wallet_amount: int = 0
    payable_amount: int = 0


def calculate_totals(
    items,
    *,
    coupon=None,
    personal_coupon=None,
    user=None,
    shipping_method: str = "normal",
    use_points: bool = False,
    use_wallet: bool = False,
) -> Totals:
    """محاسبه مبالغ سفارش از روی اقلام سبد (یا هر شیء دارای unit_price/quantity)."""
    settings_obj = SiteSetting.get_settings()

    subtotal = sum(item.unit_price * item.quantity for item in items)

    # تخفیف کد عمومی یا اختصاصی (اعتبارسنجی پیش از این انجام شده)
    discount_amount = 0
    if coupon is not None:
        discount_amount = coupon.discount_amount(subtotal)
    elif personal_coupon is not None:
        discount_amount = personal_coupon.discount_amount(subtotal)

    # امتیاز وفاداری
    points_used = 0
    points_value = 0
    if use_points and user is not None:
        from loyalty.services import max_redeem_points, point_value

        after_discount = max(0, subtotal - discount_amount)
        points_used = max_redeem_points(after_discount, user)
        points_value = points_used * max(1, point_value(user))
        points_value = min(points_value, after_discount)

    taxable = max(0, subtotal - discount_amount - points_value)
    tax_amount = taxable * settings_obj.tax_rate // 100

    # هزینه ارسال
    if not items:
        shipping_cost = 0
    elif shipping_method == "express":
        shipping_cost = settings_obj.express_shipping_cost
    else:
        shipping_cost = (
            0 if subtotal >= settings_obj.free_shipping_threshold
            else settings_obj.shipping_cost
        )

    total = taxable + tax_amount + shipping_cost

    # کیف پول
    wallet_amount = 0
    if use_wallet and user is not None:
        from wallet.services import get_account

        wallet_amount = min(get_account(user).balance, total)

    payable_amount = max(0, total - wallet_amount)

    return Totals(
        subtotal=subtotal,
        discount_amount=discount_amount,
        points_used=points_used,
        points_value=points_value,
        tax_amount=tax_amount,
        shipping_cost=shipping_cost,
        total=total,
        wallet_amount=wallet_amount,
        payable_amount=payable_amount,
    )


def estimate_cart(cart, user=None) -> Totals:
    """برآورد اولیه سبد خرید (بدون ارسال/امتیاز) برای نمایش در صفحه سبد."""
    items = list(cart.items.select_related("product", "variant"))
    return calculate_totals(
        items, coupon=cart.coupon, user=user, shipping_method="normal",
        use_points=False, use_wallet=False,
    )
