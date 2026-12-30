"""دسترسی سریع به سبد فعال — بدون ایجاد رکورد جدید (مناسب context processor)."""


def get_cart(request):
    """سبد فعال درخواست؛ اگر وجود نداشت None برمی‌گردد (ایجاد نمی‌کند)."""
    from .models import Cart

    if request.user.is_authenticated:
        return Cart.objects.filter(
            user=request.user, status=Cart.STATUS_ACTIVE
        ).prefetch_related("items__product__images", "items__variant").first()

    session_key = request.session.session_key
    if not session_key:
        return None
    return Cart.objects.filter(
        session_key=session_key, status=Cart.STATUS_ACTIVE, user__isnull=True
    ).prefetch_related("items__product__images", "items__variant").first()
