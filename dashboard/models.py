"""لاگ فعالیت مدیران — تمام عملیات حساس ثبت می‌شوند."""
from django.conf import settings
from django.db import models


class AdminActivityLog(models.Model):
    """ثبت عملیات کاربران پنل با کاربر، زمان و نوع عملیات."""

    ACTION_CHOICES = [
        ("create", "ایجاد"), ("update", "بروزرسانی"), ("delete", "حذف"),
        ("login", "ورود"), ("status", "تغییر وضعیت"), ("export", "خروجی"),
        ("finance", "عملیات مالی"), ("security", "امنیتی"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="activity_logs", verbose_name="کاربر",
    )
    action = models.CharField("عملیات", max_length=10, choices=ACTION_CHOICES, db_index=True)
    model_name = models.CharField("مدل", max_length=60, blank=True)
    object_repr = models.CharField("موضوع", max_length=200, blank=True)
    object_id = models.CharField("شناسه", max_length=40, blank=True)
    details = models.TextField("جزئیات", blank=True,
                               help_text="بدون داده حساس (رمز، شماره کامل کارت و ...)")
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "لاگ فعالیت"
        verbose_name_plural = "لاگ فعالیت‌های مدیران"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} — {self.get_action_display()} — {self.object_repr}"
