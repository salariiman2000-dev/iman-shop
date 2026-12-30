"""منطق باشگاه مشتریان: کسب، استفاده و ارتقای سطح."""
import logging

from django.db import transaction
from django.utils import timezone

from notifications.services import send_email

from .models import LoyaltyAccount, PointTransaction, Tier

logger = logging.getLogger("iman.loyalty")


def get_account(user) -> LoyaltyAccount:
    account, _created = LoyaltyAccount.objects.get_or_create(user=user)
    return account


def point_value(user) -> int:
    """ارزش ریالی هر امتیاز (تومان)."""
    from core.models import SiteSetting

    return SiteSetting.get_settings().loyalty_point_value


def points_per_toman() -> int:
    from core.models import SiteSetting

    return SiteSetting.get_settings().loyalty_points_per_toman


def max_redeem_points(subtotal: int, user) -> int:
    """حداکثر امتیازی که کاربر می‌تواند در یک سفارش استفاده کند."""
    from core.models import SiteSetting

    settings_obj = SiteSetting.get_settings()
    account = get_account(user)
    by_percent = subtotal * settings_obj.loyalty_max_redeem_percent // 100
    max_points = by_percent // max(1, settings_obj.loyalty_point_value)
    return max(0, min(account.points, max_points))


@transaction.atomic
def earn_points(user, order) -> int:
    """کسب امتیاز پس از پرداخت موفق سفارش + ارتقای سطح."""
    account = LoyaltyAccount.objects.select_for_update().get_or_create(user=user)[0]
    per = max(1, points_per_toman())
    earned = int(order.total) // per
    if earned <= 0:
        return 0
    account.points += earned
    account.lifetime_points += earned
    account.lifetime_spend += int(order.total)
    account.save(update_fields=["points", "lifetime_points", "lifetime_spend", "updated_at"])
    PointTransaction.objects.create(
        account=account, points=earned, kind="earn", order=order,
        note=f"خرید سفارش {order.number}",
    )
    update_tier(user)
    logger.info("%s امتیاز برای %s ثبت شد", earned, user.email)
    return earned


@transaction.atomic
def redeem_points(user, points: int, order) -> int:
    """استفاده از امتیاز هنگام ثبت سفارش؛ مبلغ معادل را برمی‌گرداند."""
    if points <= 0:
        return 0
    account = LoyaltyAccount.objects.select_for_update().get(user=user)
    points = min(points, account.points)
    if points <= 0:
        return 0
    value = points * max(1, point_value(user))
    account.points -= points
    account.save(update_fields=["points", "updated_at"])
    PointTransaction.objects.create(
        account=account, points=-points, kind="redeem", order=order,
        note=f"استفاده در سفارش {order.number}",
    )
    return value


def return_points(order) -> None:
    """بازگشت امتیازهای استفاده‌شده هنگام لغو سفارش."""
    for tx in order.point_transactions.filter(kind="redeem"):
        account = LoyaltyAccount.objects.select_for_update().get(pk=tx.account_id)
        account.points += -tx.points
        account.save(update_fields=["points", "updated_at"])
        PointTransaction.objects.create(
            account=account, points=-tx.points, kind="refund", order=order,
            note=f"بازگشت امتیاز سفارش لغوشده {order.number}",
        )


def update_tier(user) -> bool:
    """بروزرسانی سطح مشتری؛ اگر ارتقا رخ داد ایمیل ارسال می‌کند."""
    account = LoyaltyAccount.objects.get_or_create(user=user)[0]
    best = None
    for tier in Tier.objects.order_by("min_spend"):
        if account.lifetime_spend >= tier.min_spend:
            best = tier
    if best is not None and account.tier_id != best.pk:
        previous = account.tier
        account.tier = best
        account.save(update_fields=["tier", "updated_at"])
        if previous is None or previous.min_spend < best.min_spend:
            send_email(
                to=user.email,
                template="tier_upgraded",
                subject=f"تبریک! به سطح {best.name} رسیدید",
                context={"user": user, "tier": best, "account": account},
                log_key=f"tier:{user.pk}:{best.pk}",
            )
            logger.info("ارتقای سطح %s به %s", user.email, best.name)
        return True
    return False
