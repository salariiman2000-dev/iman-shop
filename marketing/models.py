"""کمپین‌های ایمیلی و خبرنامه — تمام ارتباطات فقط از طریق ایمیل."""
import secrets

from django.db import models
from django.utils import timezone


def generate_subscriber_token() -> str:
    """توکن یکتا برای تأیید/لغو اشتراک خبرنامه."""
    return secrets.token_hex(16)


class NewsletterSubscriber(models.Model):
    """مشترکین خبرنامه (با تأیید دو مرحله‌ای)."""

    email = models.EmailField("ایمیل", unique=True, db_index=True)
    is_confirmed = models.BooleanField("تأییدشده", default=False)
    token = models.CharField("توکن تأیید", max_length=40, unique=True,
                              default=generate_subscriber_token)
    created_at = models.DateTimeField("عضویت", auto_now_add=True)
    confirmed_at = models.DateTimeField("تأیید", null=True, blank=True)
    unsubscribed_at = models.DateTimeField("لغو اشتراک", null=True, blank=True)

    class Meta:
        verbose_name = "مشترک خبرنامه"
        verbose_name_plural = "مشترکین خبرنامه"
        ordering = ["-created_at"]

    def __str__(self):
        return self.email

    @property
    def is_active(self) -> bool:
        return self.is_confirmed and self.unsubscribed_at is None


class Campaign(models.Model):
    """کمپین ایمیلی — ارسال زمان‌بندی‌شده با دسته فرمان send_campaigns."""

    AUDIENCE_CHOICES = [
        ("newsletter", "مشترکین خبرنامه"),
        ("customers", "همه مشتریان (خریداران)"),
        ("all", "خبرنامه + مشتریان"),
    ]
    STATUS_DRAFT = "draft"
    STATUS_SCHEDULED = "scheduled"
    STATUS_SENDING = "sending"
    STATUS_SENT = "sent"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "پیش‌نویس"),
        (STATUS_SCHEDULED, "زمان‌بندی‌شده"),
        (STATUS_SENDING, "در حال ارسال"),
        (STATUS_SENT, "ارسال‌شده"),
    ]

    name = models.CharField("نام کمپین", max_length=150)
    subject = models.CharField("موضوع ایمیل", max_length=250)
    audience = models.CharField("مخاطبان", max_length=12, choices=AUDIENCE_CHOICES,
                               default="newsletter", db_index=True)
    body = models.TextField("متن ایمیل (HTML)", help_text="می‌تواند HTML ساده باشد؛ در قالب ایمیل قرار می‌گیرد.")
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES,
                              default=STATUS_DRAFT, db_index=True)
    scheduled_at = models.DateTimeField("زمان ارسال", null=True, blank=True)
    sent_at = models.DateTimeField("ارسال‌شده در", null=True, blank=True)
    recipients_count = models.PositiveIntegerField("تعداد مخاطبان", default=0)
    sent_count = models.PositiveIntegerField("تعداد ارسال", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "کمپین"
        verbose_name_plural = "کمپین‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    @property
    def is_due(self) -> bool:
        return (
            self.status == self.STATUS_SCHEDULED
            and self.scheduled_at is not None
            and self.scheduled_at <= timezone.now()
        )

    def recipients(self) -> list[str]:
        """لیست ایمیل مخاطبان کمپین."""
        emails: list[str] = []
        if self.audience in ("newsletter", "all"):
            emails += [
                sub.email for sub in NewsletterSubscriber.objects.filter(
                    is_confirmed=True, unsubscribed_at__isnull=True,
                )
            ]
        if self.audience in ("customers", "all"):
            from accounts.models import User

            emails += list(
                User.objects.filter(is_active=True, email_verified=True)
                .exclude(email__in=emails).values_list("email", flat=True)
            )
        return sorted(set(emails))
