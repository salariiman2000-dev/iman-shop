"""مدل‌های پرداخت: تراکنش درگاه و بازپرداخت."""
from django.db import models


class Payment(models.Model):
    """پرداخت درگاه زیبال برای سفارش (تأیید همیشه سمت سرور)."""

    METHOD_ZIBAL = "zibal"
    METHOD_CHOICES = [(METHOD_ZIBAL, "درگاه زیبال")]

    STATUS_PENDING = "pending"
    STATUS_SUCCESS = "success"
    STATUS_FAILED = "failed"
    STATUS_CANCELED = "canceled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار"),
        (STATUS_SUCCESS, "موفق"),
        (STATUS_FAILED, "ناموفق"),
        (STATUS_CANCELED, "لغوشده توسط کاربر"),
    ]

    order = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE,
        related_name="payments", verbose_name="سفارش",
    )
    method = models.CharField("روش", max_length=10, choices=METHOD_CHOICES, default=METHOD_ZIBAL)
    amount = models.BigIntegerField("مبلغ (تومان)")
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES,
                             default=STATUS_PENDING, db_index=True)
    track_id = models.CharField("شناسه زیبال (trackId)", max_length=40, unique=True,
                               null=True, blank=True, db_index=True)
    ref_number = models.CharField("شماره مرجع", max_length=60, blank=True)
    card_masked = models.CharField("کارت (پوشانده‌شده)", max_length=20, blank=True,
                                   help_text="فقط ۴ رقم آخر؛ اطلاعات کامل کارت ذخیره نمی‌شود.")
    result_code = models.PositiveSmallIntegerField("کد نتیجه", null=True, blank=True)
    result_message = models.CharField("پیام نتیجه", max_length=200, blank=True)
    raw_response = models.JSONField("پاسخ خام درگاه", null=True, blank=True)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True, db_index=True)
    verified_at = models.DateTimeField("تأیید", null=True, blank=True)

    class Meta:
        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.order.number} — {self.amount:,} ({self.get_status_display()})"

    @property
    def is_success(self) -> bool:
        return self.status == self.STATUS_SUCCESS


class Refund(models.Model):
    """ساختار مدیریت بازپرداخت (درگاه یا کیف پول)."""

    STATUS_PENDING = "pending"
    STATUS_WALLET = "wallet"
    STATUS_PROCESSED = "processed"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار اقدام"),
        (STATUS_WALLET, "واریز به کیف پول مشتری"),
        (STATUS_PROCESSED, "بازگردانی از درگاه انجام شد"),
        (STATUS_REJECTED, "رد شد"),
    ]

    payment = models.ForeignKey(
        Payment, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="refunds", verbose_name="پرداخت",
    )
    order = models.ForeignKey(
        "orders.Order", on_delete=models.CASCADE,
        related_name="refunds", verbose_name="سفارش",
    )
    amount = models.BigIntegerField("مبلغ (تومان)")
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES,
                              default=STATUS_PENDING)
    note = models.CharField("توضیح", max_length=300, blank=True)
    created_by = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="created_refunds", verbose_name="ایجادکننده",
    )
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    processed_at = models.DateTimeField("انجام", null=True, blank=True)

    class Meta:
        verbose_name = "بازپرداخت"
        verbose_name_plural = "بازپرداخت‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"بازپرداخت {self.order.number} — {self.amount:,}"
