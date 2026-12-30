"""صفحه کیف پول در پنل کاربر."""
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .services import get_account


@require_GET
def wallet_view(request):
    if not request.user.is_authenticated:
        from django.shortcuts import redirect

        return redirect("accounts:login")

    account = get_account(request.user)
    transactions = account.transactions.select_related("order")[:50]
    return render(request, "accounts/panel/wallet.html", {
        "account": account,
        "transactions": transactions,
    })
