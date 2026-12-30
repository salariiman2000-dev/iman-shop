"""منطق کیف پول — همه تغییرات موجودی اتمیک انجام می‌شوند."""
from django.db import transaction

from .models import WalletAccount, WalletTransaction


def get_account(user) -> WalletAccount:
    """حساب کیف پول کاربر (در صورت نبود، ایجاد می‌شود)."""
    account, _created = WalletAccount.objects.get_or_create(user=user)
    return account


@transaction.atomic
def credit_wallet(*, user, amount: int, kind: str, description: str = "",
                 order=None, gift_card=None) -> WalletTransaction:
    """افزایش اعتبار کیف پول."""
    if amount <= 0:
        raise ValueError("مبلغ اعتبار باید مثبت باشد.")
    account = WalletAccount.objects.select_for_update().get_or_create(user=user)[0]
    account.balance += amount
    account.save(update_fields=["balance"])
    return WalletTransaction.objects.create(
        account=account, amount=amount, kind=kind,
        description=description, order=order, gift_card=gift_card,
        balance_after=account.balance,
    )


@transaction.atomic
def debit_wallet(*, user, amount: int, description: str = "",
                 order=None) -> WalletTransaction | None:
    """برداشت از کیف پول؛ اگر موجودی کافی نبود None برمی‌گرداند."""
    if amount <= 0:
        raise ValueError("مبلغ برداشت باید مثبت باشد.")
    try:
        account = WalletAccount.objects.select_for_update().get(user=user)
    except WalletAccount.DoesNotExist:
        return None
    if account.balance < amount:
        return None
    account.balance -= amount
    account.save(update_fields=["balance"])
    return WalletTransaction.objects.create(
        account=account, amount=-amount, kind="purchase",
        description=description, order=order,
        balance_after=account.balance,
    )
