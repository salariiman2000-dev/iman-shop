"""سیستم امتیاز وفاداری و سطح مشتریان."""
from django.conf import settings
from django.db import models


class Tier(models.Model):
    """سطح مشتری بر اساس مجموع خرید (تومان)."""

    name = models.CharField("نام سطح", max_length=50)
    min_spend = models.BigIntegerField("حداقل مجموع خرید", default=0, db_index=True)
    color_hex = models.CharField("رنگ سطح", max_length=7, default="#8d6e63")
    benefits = models.TextField("مزایا", blank=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "سطح مشتری"
        verbose_name_plural = "سطوح مشتریان"
        ordering = ["sort_order", "min_spend"]

    def __str__(self):
        return self.name


class LoyaltyAccount(models.Model):
    """حساب وفاداری هر کاربر: امتیازها و مجموع خرید."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="loyalty_account", verbose_name="کاربر",
    )
    points = models.BigIntegerField("امتیازهای قابل استفاده", default=0)
    lifetime_points = models.BigIntegerField("مجموع امتیازهای کسب‌شده", default=0)
    lifetime_spend = models.BigIntegerField("مجموع خرید (تومان)", default=0)
    tier = models.ForeignKey(
        Tier, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="members", verbose_name="سطح فعلی",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "حساب وفاداری"
        verbose_name_plural = "حساب‌های وفاداری"

    def __str__(self):
        return f"وفاداری {self.user}"

    @property
    def tier_name(self) -> str:
        return self.tier.name if self.tier else "برنزی"

    def progress_to_next_tier(self):
        """فاصله تا سطح بعدی برای نمایش نوار پیشرفت."""
        tiers = list(Tier.objects.order_by("min_spend"))
        if not tiers:
            return None
        current = None
        for tier in tiers:
            if self.lifetime_spend >= tier.min_spend:
                current = tier
        for tier in tiers:
            if current is None or tier.min_spend > current.min_spend:
                next_tier = tier
                base = current.min_spend if current else 0
                span = next_tier.min_spend - base
                done = self.lifetime_spend - base
                return {
                    "current": current,
                    "next": next_tier,
                    "percent": min(100, round(done * 100 / span)) if span > 0 else 100,
                    "remaining": max(0, next_tier.min_spend - self.lifetime_spend),
                }
        return {"current": tiers[-1], "next": None, "percent": 100, "remaining": 0}


class PointTransaction(models.Model):
    """تراکنش امتیاز: کسب، استفاده یا اصلاح."""

    KIND_EARN = "earn"
    KIND_REDEEM = "redeem"
    KIND_REFUND = "refund"
    KIND_ADJUST = "adjust"
    KIND_CHOICES = [
        (KIND_EARN, "کسب از خرید"),
        (KIND_REDEEM, "استفاده در سفارش"),
        (KIND_REFUND, "بازگشت از لغو سفارش"),
        (KIND_ADJUST, "اقدام اپراتور"),
    ]

    account = models.ForeignKey(
        LoyaltyAccount, on_delete=models.CASCADE,
        related_name="transactions", verbose_name="حساب",
    )
    points = models.BigIntegerField("امتیاز (+/−)")
    kind = models.CharField("نوع", max_length=8, choices=KIND_CHOICES, db_index=True)
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="point_transactions", verbose_name="سفارش",
    )
    note = models.CharField("توضیح", max_length=200, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "تراکنش امتیاز"
        verbose_name_plural = "تراکنش‌های امتیاز"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.points:+d} امتیاز — {self.account.user}"
