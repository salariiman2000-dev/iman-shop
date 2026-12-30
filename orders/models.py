"""سفارش‌ها: سفارش، اقلام با Snapshot قیمت و تاریخچه وضعیت."""
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_order_number() -> str:
    """شماره سفارش خوانا: IM-YYMMDD-XXXXXX"""
    now = timezone.localtime()
    return f"IM-{now.strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"


class Order(models.Model):
    """سفارش کاربر — قیمت‌ها هنگام ثبت از سمت سرور محاسبه و ثبت می‌شوند."""

    STATUS_PENDING_PAYMENT = "pending_payment"
    STATUS_PAID = "paid"
    STATUS_PROCESSING = "processing"
    STATUS_SHIPPED = "shipped"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELED = "canceled"
    STATUS_REFUNDED = "refunded"
    STATUS_CHOICES = [
        (STATUS_PENDING_PAYMENT, "در انتظار پرداخت"),
        (STATUS_PAID, "پرداخت‌شده"),
        (STATUS_PROCESSING, "در حال آماده‌سازی"),
        (STATUS_SHIPPED, "ارسال‌شده"),
        (STATUS_DELIVERED, "تحویل‌شده"),
        (STATUS_CANCELED, "لغوشده"),
        (STATUS_REFUNDED, "مرجوع‌شده"),
    ]
    # وضعیت‌هایی که مالکیت «پرداخت‌شده» دارند
    PAID_STATUSES = [STATUS_PAID, STATUS_PROCESSING, STATUS_SHIPPED, STATUS_DELIVERED, STATUS_REFUNDED]

    number = models.CharField("شماره سفارش", max_length=30, unique=True, db_index=True,
                               default=generate_order_number, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="orders", verbose_name="کاربر",
    )

    # Snapshot آدرس ارسال
    receiver_name = models.CharField("نام گیرنده", max_length=100)
    receiver_phone = models.CharField("موبایل گیرنده", max_length=15)
    province = models.CharField("استان", max_length=50)
    city = models.CharField("شهر", max_length=50)
    postal_code = models.CharField("کد پستی", max_length=10)
    address_line = models.TextField("نشانی کامل")

    SHIPPING_NORMAL = "normal"
    SHIPPING_EXPRESS = "express"
    SHIPPING_CHOICES = [
        (SHIPPING_NORMAL, "پست عادی"),
        (SHIPPING_EXPRESS, "ارسال فوری"),
    ]
    shipping_method = models.CharField("روش ارسال", max_length=10, choices=SHIPPING_CHOICES,
                                       default=SHIPPING_NORMAL)

    # مبالغ (تومان) — همه از سمت سرور
    subtotal = models.BigIntegerField("جمع اقلام", default=0)
    discount_amount = models.BigIntegerField("تخفیف کد", default=0)
    points_used = models.IntegerField("امتیازهای استفاده‌شده", default=0)
    points_value = models.BigIntegerField("ارزش امتیازها", default=0)
    tax_amount = models.BigIntegerField("مالیات", default=0)
    shipping_cost = models.BigIntegerField("هزینه ارسال", default=0)
    total = models.BigIntegerField("مبلغ کل", default=0)
    wallet_amount = models.BigIntegerField("پرداخت از کیف پول", default=0)
    payable_amount = models.BigIntegerField("قابل پرداخت درگاه", default=0)

    coupon = models.ForeignKey(
        "discounts.Coupon", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="orders", verbose_name="کد تخفیف",
    )
    personal_coupon = models.ForeignKey(
        "discounts.PersonalCoupon", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="orders", verbose_name="کد اختصاصی",
    )

    tracking_code = models.CharField("کد رهگیری پستی", max_length=40, blank=True)
    note = models.CharField("یادداشت مشتری", max_length=300, blank=True)
    status = models.CharField("وضعیت", max_length=20, choices=STATUS_CHOICES,
                              default=STATUS_PENDING_PAYMENT, db_index=True)
    created_at = models.DateTimeField("ثبت", auto_now_add=True, db_index=True)
    paid_at = models.DateTimeField("پرداخت", null=True, blank=True)
    canceled_at = models.DateTimeField("لغو", null=True, blank=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return self.number

    # --- قوانین وضعیت ------------------------------------------------------
    @property
    def status_label(self) -> str:
        return self.get_status_display()

    @property
    def is_paid(self) -> bool:
        return self.status in self.PAID_STATUSES

    @property
    def can_user_cancel(self) -> bool:
        """لغو توسط مشتری فقط پیش از آماده‌سازی/ارسال مجاز است."""
        return self.status in (
            self.STATUS_PENDING_PAYMENT, self.STATUS_PAID, self.STATUS_PROCESSING,
        )

    @property
    def total_items_quantity(self) -> int:
        return sum(item.quantity for item in self.items.all())

    @property
    def timeline(self):
        return self.status_history.select_related("by").order_by("created_at")


class OrderItem(models.Model):
    """قلم سفارش با Snapshot کامل مشخصات و قیمت هنگام خرید."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "products.Product", on_delete=models.PROTECT,
        related_name="order_items", verbose_name="محصول",
    )
    variant = models.ForeignKey(
        "products.ProductVariant", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="order_items", verbose_name="تنوع",
    )
    name = models.CharField("نام محصول (Snapshot)", max_length=250)
    sku = models.CharField("کد تنوع", max_length=60, blank=True)
    attributes = models.CharField("مشخصات تنوع", max_length=250, blank=True)
    unit_price = models.BigIntegerField("قیمت واحد (Snapshot)")
    unit_price_before_discount = models.BigIntegerField("قیمت قبل از تخفیف", default=0)
    quantity = models.PositiveIntegerField("تعداد")
    line_total = models.BigIntegerField("جمع ردیف")

    class Meta:
        verbose_name = "قلم سفارش"
        verbose_name_plural = "اقلام سفارش"

    def __str__(self):
        return f"{self.name} × {self.quantity}"


class OrderStatusHistory(models.Model):
    """تاریخچه تغییر وضعیت سفارش — پایه Timeline پیگیری."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="status_history",
    )
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField("وضعیت جدید", max_length=20)
    note = models.CharField("توضیح", max_length=300, blank=True)
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="order_changes", verbose_name="تغییردهنده",
    )
    created_at = models.DateTimeField("زمان", auto_now_add=True)

    class Meta:
        verbose_name = "تغییر وضعیت سفارش"
        verbose_name_plural = "تاریخچه وضعیت سفارش‌ها"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.order.number}: {self.to_status}"
