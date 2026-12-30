"""ثبت هزینه‌ها برای محاسبه سود خالص."""
from django.conf import settings
from django.db import models


class Expense(models.Model):
    """هزینه‌های کسب‌وکار — مبنای گزارش سود و زیان."""

    CATEGORY_CHOICES = [
        ("ads", "تبلیغات"),
        ("operations", "عملیاتی"),
        ("salary", "دستمزد"),
        ("logistics", "لجستیک و ارسال"),
        ("software", "نرم‌افزار و سرویس"),
        ("other", "سایر"),
    ]

    title = models.CharField("عنوان هزینه", max_length=200)
    amount = models.BigIntegerField("مبلغ (تومان)")
    category = models.CharField("دسته", max_length=12, choices=CATEGORY_CHOICES,
                                default="other", db_index=True)
    date = models.DateField("تاریخ هزینه", db_index=True)
    note = models.CharField("توضیح", max_length=300, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="expenses", verbose_name="ثبت‌کننده",
    )
    created_at = models.DateTimeField("ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "هزینه"
        verbose_name_plural = "هزینه‌ها"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.title} — {self.amount:,}"
