"""سبد خرید دائمی (متصل به کاربر یا نشست مرورگر)."""
from django.conf import settings
from django.db import models


class Cart(models.Model):
    """سبد خرید — بین دستگاه‌های کاربر همگام می‌شود."""

    STATUS_ACTIVE = "active"
    STATUS_CONVERTED = "converted"  # به سفارش تبدیل شده
    STATUS_ABANDONED = "abandoned"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "فعال"),
        (STATUS_CONVERTED, "تبدیل به سفارش"),
        (STATUS_ABANDONED, "رهاشده"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
        related_name="carts", verbose_name="کاربر",
    )
    session_key = models.CharField(max_length=40, blank=True, db_index=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE, db_index=True)
    coupon = models.ForeignKey(
        "discounts.Coupon", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="carts", verbose_name="کد تخفیف",
    )
    # یادآور سبد رهاشده (فقط ایمیل؛ بدون پیامک)
    reminded_at = models.DateTimeField(null=True, blank=True)
    reminder_count = models.PositiveSmallIntegerField("تعداد یادآوری", default=0)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    last_activity = models.DateTimeField("آخرین فعالیت", auto_now=True, db_index=True)

    class Meta:
        verbose_name = "سبد خرید"
        verbose_name_plural = "سبدهای خرید"
        ordering = ["-last_activity"]
        indexes = [
            models.Index(fields=["status", "last_activity"]),
            models.Index(fields=["user", "status"]),
        ]

    def __str__(self):
        owner = self.user.email if self.user else self.session_key or "مهمان"
        return f"سبد {owner}"

    @property
    def total_quantity(self) -> int:
        return sum(item.quantity for item in self.items.all())

    @property
    def items_count(self) -> int:
        return self.items.count()

    @property
    def is_empty(self) -> bool:
        return self.items_count == 0

    def touch(self):
        from django.utils import timezone

        Cart.objects.filter(pk=self.pk).update(last_activity=timezone.now())

    @property
    def last_activity_jalali(self) -> str:
        from core.utils.jalali import format_jalali
        from core.utils.text import to_persian_digits

        return to_persian_digits(format_jalali(self.last_activity))


class CartItem(models.Model):
    """قلم سبد خرید — محصول یا تنوع مشخص."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE,
        related_name="cart_items", verbose_name="محصول",
    )
    variant = models.ForeignKey(
        "products.ProductVariant", null=True, blank=True, on_delete=models.CASCADE,
        related_name="cart_items", verbose_name="تنوع",
    )
    quantity = models.PositiveIntegerField("تعداد", default=1)
    created_at = models.DateTimeField("افزوده‌شده", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "قلم سبد"
        verbose_name_plural = "اقلام سبد"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["cart", "product"])]

    def __str__(self):
        return f"{self.product} × {self.quantity}"

    @property
    def unit_price(self) -> int:
        """قیمت واحد لحظه‌ای — همیشه از سمت سرور محاسبه می‌شود."""
        if self.variant:
            return self.variant.effective_price
        return self.product.effective_price

    @property
    def unit_price_before_discount(self) -> int:
        if self.variant:
            return int(self.variant.price)
        return int(self.product.price)

    @property
    def line_total(self) -> int:
        return self.unit_price * self.quantity

    @property
    def available_stock(self) -> int:
        if self.variant:
            return self.variant.stock
        return self.product.total_stock

    @property
    def variant_title(self) -> str:
        if not self.variant:
            return ""
        return self.variant.attributes_display
