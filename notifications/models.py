"""ثبت لاگ ایمیل‌های ارسالی — برای جلوگیری از ارسال تکراری و پایش."""
from django.conf import settings
from django.db import models


class EmailLog(models.Model):
    """هر ایمیل ارسالی سیستم اینجا ثبت می‌شود."""

    to_email = models.EmailField("گیرنده", db_index=True)
    template = models.CharField("قالب", max_length=100, db_index=True)
    subject = models.CharField("موضوع", max_length=250)
    log_key = models.CharField(
        "کلید یکتا (جلوگیری از تکرار)", max_length=250, blank=True, db_index=True,
    )
    ok = models.BooleanField("ارسال موفق", default=True)
    error = models.TextField("خطا", blank=True)
    created_at = models.DateTimeField("زمان ارسال", auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="emails", verbose_name="کاربر",
    )

    class Meta:
        verbose_name = "ایمیل ارسالی"
        verbose_name_plural = "ایمیل‌های ارسالی"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.to_email} — {self.template}"
