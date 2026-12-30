"""سیستم تیکتینگ، شکایات، پاسخ‌های آماده و اپراتورها."""
from django.conf import settings
from django.db import models

from core.utils.validators import image_extension_validator, MaxImageSizeValidator


class Ticket(models.Model):
    """تیکت پشتیبانی — شامل شکایات مرتبط با سفارش."""

    CATEGORY_CHOICES = [
        ("general", "سؤال عمومی"),
        ("order", "سفارش و ارسال"),
        ("payment", "پرداخت"),
        ("product", "محصول"),
        ("return", "بازگشت کالا"),
        ("complaint", "شکایت"),
    ]
    PRIORITY_CHOICES = [
        ("low", "کم"), ("normal", "معمولی"), ("high", "مهم"), ("urgent", "فوری"),
    ]
    STATUS_CHOICES = [
        ("open", "باز"),
        ("answered", "پاسخ داده‌شده"),
        ("in_progress", "در حال بررسی"),
        ("closed", "بسته‌شده"),
    ]

    code = models.CharField("کد تیکت", max_length=20, unique=True, db_index=True,
                            editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="tickets", verbose_name="کاربر",
    )
    subject = models.CharField("موضوع", max_length=200)
    category = models.CharField("دسته", max_length=12, choices=CATEGORY_CHOICES,
                               default="general", db_index=True)
    priority = models.CharField("اولویت", max_length=8, choices=PRIORITY_CHOICES,
                                default="normal", db_index=True)
    status = models.CharField("وضعیت", max_length=12, choices=STATUS_CHOICES,
                              default="open", db_index=True)
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="tickets", verbose_name="سفارش مرتبط (شکایت)",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="assigned_tickets", verbose_name="اپراتور پاسخگو",
    )
    rating = models.PositiveSmallIntegerField("امتیاز رضایت (۱ تا ۵)", null=True, blank=True)
    rating_comment = models.CharField("نظر رضایت", max_length=300, blank=True)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("بروزرسانی", auto_now=True)
    closed_at = models.DateTimeField("بسته‌شدن", null=True, blank=True)

    class Meta:
        verbose_name = "تیکت"
        verbose_name_plural = "تیکت‌ها"
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["status", "priority"])]

    def __str__(self):
        return f"{self.code} — {self.subject}"

    def save(self, *args, **kwargs):
        if not self.code:
            import secrets

            self.code = f"TK-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)


class TicketMessage(models.Model):
    """پیام‌های داخل تیکت با امکان پیوست."""

    ticket = models.ForeignKey(
        Ticket, on_delete=models.CASCADE, related_name="messages", verbose_name="تیکت",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="ticket_messages", verbose_name="فرستنده",
    )
    body = models.TextField("متن پیام", max_length=3000)
    attachment = models.FileField(
        "پیوست", upload_to="tickets/%Y/%m/", blank=True,
        validators=[image_extension_validator, MaxImageSizeValidator(max_mb=5)],
    )
    is_from_staff = models.BooleanField("پیام اپراتور", default=False)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "پیام تیکت"
        verbose_name_plural = "پیام‌های تیکت‌ها"
        ordering = ["created_at"]

    def __str__(self):
        return f"پیام در {self.ticket}"


class CannedResponse(models.Model):
    """پاسخ‌های آماده برای سرعت پاسخگویی اپراتورها."""

    title = models.CharField("عنوان", max_length=120)
    body = models.TextField("متن پاسخ")
    category = models.CharField(
        "دسته مرتبط", max_length=12, choices=Ticket.CATEGORY_CHOICES,
        default="general", db_index=True,
    )
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "پاسخ آماده"
        verbose_name_plural = "پاسخ‌های آماده"
        ordering = ["category", "title"]

    def __str__(self):
        return self.title


class OperatorProfile(models.Model):
    """وضعیت اپراتور پشتیبانی (برای چت آنلاین)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="operator_profile", verbose_name="کاربر",
    )
    is_online = models.BooleanField("آنلاین", default=False)
    max_chats = models.PositiveSmallIntegerField("حداکثر چت همزمان", default=3)
    is_support_operator = models.BooleanField("اپراتور پشتیبانی", default=True)

    class Meta:
        verbose_name = "اپراتور"
        verbose_name_plural = "اپراتورها"

    def __str__(self):
        return f"اپراتور {self.user.full_name}"

    @classmethod
    def online_count(cls) -> int:
        return cls.objects.filter(is_online=True, user__is_active=True).count()
