"""چت آنلاین مشتری با اپراتور (بر پایه polling — بدون WebSocket)."""
from django.conf import settings
from django.db import models


class ChatSession(models.Model):
    """جلسه گفتگوی مشتری با پشتیبانی."""

    STATUS_WAITING = "waiting"
    STATUS_OPEN = "open"
    STATUS_CLOSED = "closed"
    STATUS_CHOICES = [
        (STATUS_WAITING, "در انتظار اپراتور"),
        (STATUS_OPEN, "در گفتگو"),
        (STATUS_CLOSED, "بسته‌شده"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="chat_sessions", verbose_name="کاربر",
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="operator_chats", verbose_name="اپراتور",
    )
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="chat_sessions", verbose_name="سفارش مرتبط",
    )
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES,
                              default=STATUS_WAITING, db_index=True)
    created_at = models.DateTimeField("شروع", auto_now_add=True, db_index=True)
    last_message_at = models.DateTimeField("آخرین پیام", auto_now_add=True, db_index=True)
    closed_at = models.DateTimeField("بسته‌شدن", null=True, blank=True)

    class Meta:
        verbose_name = "جلسه چت"
        verbose_name_plural = "جلسات چت"
        ordering = ["-last_message_at"]

    def __str__(self):
        return f"چت {self.user} ({self.get_status_display()})"


class ChatMessage(models.Model):
    """پیام چت — فرستنده کاربر یا اپراتور."""

    session = models.ForeignKey(
        ChatSession, on_delete=models.CASCADE, related_name="messages",
        verbose_name="جلسه",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="chat_messages", verbose_name="فرستنده",
    )
    text = models.TextField("متن", max_length=2000)
    attachment = models.FileField("پیوست", upload_to="chat/%Y/%m/", blank=True)
    is_from_operator = models.BooleanField("پیام اپراتور", default=False)
    read_by_operator = models.BooleanField(default=False, db_index=True)
    read_by_user = models.BooleanField(default=True)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "پیام چت"
        verbose_name_plural = "پیام‌های چت"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.sender}: {self.text[:30]}"

    def as_dict(self) -> dict:
        """قالب خروجی برای API چت."""
        from core.utils.jalali import format_jalali
        from core.utils.text import to_persian_digits

        return {
            "id": self.pk,
            "text": self.text,
            "attachment": self.attachment.url if self.attachment else "",
            "operator": self.is_from_operator,
            "sender_name": self.sender.full_name,
            "time": to_persian_digits(format_jalali(self.created_at, with_time=True)),
            "created_at": self.created_at.isoformat(),
        }
