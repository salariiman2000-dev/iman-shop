"""کدهای تخفیف (عمومی/اختصاصی)، کارت هدیه و سوابق استفاده."""
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_code(prefix: str = "") -> str:
    """تولید کد امن با حروف بزرگ و ارقام (بدون کاراکترهای مبهم)."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return prefix + "".join(secrets.choice(alphabet) for _ in range(10))


def generate_gift_code() -> str:
    """پیش‌فرض کد کارت هدیه."""
    return generate_code("GIFT-")


class Coupon(models.Model):
    """کد تخفیف عمومی — درصدی یا مبلغ ثابت."""

    KIND_PERCENT = "percent"
    KIND_FIXED = "fixed"
    KIND_CHOICES = [
        (KIND_PERCENT, "درصدی"),
        (KIND_FIXED, "مبلغ ثابت"),
    ]

    code = models.CharField("کد", max_length=40, unique=True, db_index=True)
    kind = models.CharField("نوع", max_length=10, choices=KIND_CHOICES, default=KIND_PERCENT)
    value = models.BigIntegerField("مقدار (درصد یا تومان)")
    max_discount = models.BigIntegerField(
        "سقف تخفیف (تومان)", null=True, blank=True,
        help_text="فقط برای تخفیف درصدی؛ خالی = بدون سقف.",
    )
    min_order_amount = models.BigIntegerField("حداقل مبلغ سفارش", default=0)
    valid_from = models.DateTimeField("شروع اعتبار", null=True, blank=True)
    valid_until = models.DateTimeField("پایان اعتبار", null=True, blank=True)
    usage_limit = models.PositiveIntegerField("سقف تعداد استفاده", null=True, blank=True)
    used_count = models.PositiveIntegerField("تعداد استفاده", default=0)
    per_user_limit = models.PositiveSmallIntegerField("سقف استفاده هر کاربر", default=1)
    first_purchase_only = models.BooleanField("فقط اولین خرید", default=False)
    is_active = models.BooleanField("فعال", default=True)
    occasion = models.CharField("مناسبت", max_length=100, blank=True,
                                help_text="مثلاً: جشنواره نوروز")
    products = models.ManyToManyField(
        "products.Product", blank=True, related_name="coupons", verbose_name="محصولات مجاز",
        help_text="خالی = همه محصولات.",
    )
    categories = models.ManyToManyField(
        "categories.Category", blank=True, related_name="coupons",
        verbose_name="دسته‌های مجاز", help_text="خالی = همه دسته‌ها.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "کد تخفیف"
        verbose_name_plural = "کدهای تخفیف"
        ordering = ["-created_at"]

    def __str__(self):
        return self.code

    # --- اعتبارسنجی --------------------------------------------------------
    @property
    def is_in_period(self) -> bool:
        now = timezone.now()
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        return True

    @property
    def is_available(self) -> bool:
        if not self.is_active or not self.is_in_period:
            return False
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return False
        return True

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def discount_amount(self, subtotal: int) -> int:
        """مبلغ تخفیف برای سبد داده‌شده."""
        if self.kind == self.KIND_PERCENT:
            amount = subtotal * int(self.value) // 100
            if self.max_discount:
                amount = min(amount, int(self.max_discount))
        else:
            amount = int(self.value)
        return max(0, min(amount, subtotal))


class CouponRedemption(models.Model):
    """سابقه استفاده هر کاربر از کد تخفیف."""

    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name="redemptions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coupon_redemptions",
    )
    order = models.OneToOneField(
        "orders.Order", on_delete=models.CASCADE,
        related_name="coupon_redemption", verbose_name="سفارش",
    )
    amount = models.BigIntegerField("مبلغ تخفیف")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "استفاده از کد تخفیف"
        verbose_name_plural = "سوابق استفاده از کد تخفیف"

    def __str__(self):
        return f"{self.user} × {self.coupon.code}"


class PersonalCoupon(models.Model):
    """کد تخفیف اختصاصی یک کاربر — هدیه خوش‌آمدگویی، وفاداری و ..."""

    KIND_PERCENT = "percent"
    KIND_FIXED = "fixed"
    KIND_CHOICES = [(KIND_PERCENT, "درصدی"), (KIND_FIXED, "مبلغ ثابت")]

    SOURCE_WELCOME = "welcome"
    SOURCE_LOYALTY = "loyalty"
    SOURCE_ADMIN = "admin"
    SOURCE_CHOICES = [
        (SOURCE_WELCOME, "هدیه خوش‌آمدگویی"), (SOURCE_LOYALTY, "باشگاه مشتریان"),
        (SOURCE_ADMIN, "اختصاصی توسط اپراتور"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="personal_coupons", verbose_name="کاربر",
    )
    code = models.CharField("کد", max_length=40, unique=True, db_index=True)
    kind = models.CharField("نوع", max_length=10, choices=KIND_CHOICES, default=KIND_PERCENT)
    value = models.BigIntegerField("مقدار (درصد یا تومان)")
    max_discount = models.BigIntegerField("سقف تخفیف", null=True, blank=True)
    min_order_amount = models.BigIntegerField("حداقل مبلغ سفارش", default=0)
    valid_until = models.DateTimeField("اعتبار تا", null=True, blank=True)
    used_at = models.DateTimeField("زمان استفاده", null=True, blank=True)
    used_in = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="personal_coupon_uses", verbose_name="سفارش استفاده‌شده",
    )
    source = models.CharField("منبع", max_length=10, choices=SOURCE_CHOICES, default=SOURCE_ADMIN)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "کد تخفیف اختصاصی"
        verbose_name_plural = "کدهای تخفیف اختصاصی"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} ← {self.code}"

    @property
    def is_usable(self) -> bool:
        if self.used_at is not None:
            return False
        if self.valid_until and timezone.now() > self.valid_until:
            return False
        return True

    @property
    def title(self) -> str:
        value = f"{self.value}٪" if self.kind == self.KIND_PERCENT else f"{self.value:,} تومان"
        return f"تخفیف {value}"

    def discount_amount(self, subtotal: int) -> int:
        if self.kind == self.KIND_PERCENT:
            amount = subtotal * int(self.value) // 100
            if self.max_discount:
                amount = min(amount, int(self.max_discount))
        else:
            amount = int(self.value)
        return max(0, min(amount, subtotal))

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class GiftCard(models.Model):
    """کارت هدیه — اعتبارش پس از استفاده به کیف پول منتقل می‌شود."""

    code = models.CharField("کد", max_length=40, unique=True, db_index=True,
                            default=generate_gift_code)
    initial_amount = models.BigIntegerField("مبلغ اولیه (تومان)")
    balance = models.BigIntegerField("اعتبار باقیمانده", default=0)
    expires_at = models.DateTimeField("انقضا", null=True, blank=True)
    is_active = models.BooleanField("فعال", default=True)
    redeemed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="redeemed_gift_cards", verbose_name="بهره‌بردار",
    )
    redeemed_at = models.DateTimeField("زمان استفاده", null=True, blank=True)
    message = models.CharField("پیام هدیه", max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "کارت هدیه"
        verbose_name_plural = "کارت‌های هدیه"
        ordering = ["-created_at"]

    def __str__(self):
        return self.code

    @property
    def is_usable(self) -> bool:
        if not self.is_active or self.redeemed_at is not None or self.balance <= 0:
            return False
        if self.expires_at and timezone.now() > self.expires_at:
            return False
        return True

    def save(self, *args, **kwargs):
        if self.pk is None and self.balance == 0:
            self.balance = self.initial_amount
        super().save(*args, **kwargs)
