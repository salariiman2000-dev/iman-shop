"""کیف پول اختصاصی کاربران."""
from django.conf import settings
from django.db import models


class WalletAccount(models.Model):
    """حساب کیف پول هر کاربر."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="wallet_account", verbose_name="کاربر",
    )
    balance = models.BigIntegerField("موجودی (تومان)", default=0)

    class Meta:
        verbose_name = "کیف پول"
        verbose_name_plural = "کیف‌های پول"

    def __str__(self):
        return f"کیف پول {self.user}"


class WalletTransaction(models.Model):
    """تراکنش‌های کیف پول."""

    KIND_GIFT_CARD = "gift_card"
    KIND_REFUND = "refund"
    KIND_PURCHASE = "purchase"
    KIND_ADMIN = "admin"

    KIND_CHOICES = [
        (KIND_GIFT_CARD, "کارت هدیه"),
        (KIND_REFUND, "بازپرداخت سفارش"),
        (KIND_PURCHASE, "خرید از کیف پول"),
        (KIND_ADMIN, "اقدام اپراتور"),
    ]

    account = models.ForeignKey(
        WalletAccount, on_delete=models.CASCADE,
        related_name="transactions", verbose_name="حساب",
    )
    amount = models.BigIntegerField("مبلغ (+ اعتبار / − برداشت)")
    kind = models.CharField("نوع", max_length=12, choices=KIND_CHOICES, db_index=True)
    description = models.CharField("شرح", max_length=250, blank=True)
    order = models.ForeignKey(
        "orders.Order", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="wallet_transactions", verbose_name="سفارش مرتبط",
    )
    gift_card = models.ForeignKey(
        "discounts.GiftCard", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="wallet_transactions", verbose_name="کارت هدیه",
    )
    balance_after = models.BigIntegerField("موجودی پس از تراکنش", default=0)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "تراکنش کیف پول"
        verbose_name_plural = "تراکنش‌های کیف پول"
        ordering = ["-created_at"]

    def __str__(self):
        sign = "+" if self.amount >= 0 else "−"
        return f"{sign}{abs(self.amount):,} — {self.account.user}"
