"""منطق تجاری سبد خرید."""
import logging

from django.utils import timezone

from .models import Cart, CartItem

logger = logging.getLogger("iman.cart")


def get_or_create_cart(request) -> Cart:
    """سبد فعال کاربر؛ در صورت نبود ایجاد می‌شود (برای مهمان با نشست)."""
    if request.user.is_authenticated:
        cart, _created = Cart.objects.get_or_create(
            user=request.user, status=Cart.STATUS_ACTIVE
        )
        return cart

    if not request.session.session_key:
        request.session.create()
    cart, _created = Cart.objects.get_or_create(
        session_key=request.session.session_key,
        user__isnull=True,
        status=Cart.STATUS_ACTIVE,
    )
    return cart


def add_item(cart: Cart, product, variant, quantity: int) -> tuple[bool, str, CartItem | None]:
    """افزودن محصول به سبد با بررسی موجودی و تنوع الزامی."""
    quantity = max(1, min(int(quantity or 1), 20))

    if product.kind == product.KIND_VARIABLE and variant is None:
        variant = product.variants.filter(is_active=True, stock__gt=0).first()
        if variant is None:
            return False, "این محصول فعلاً موجود نیست.", None

    if variant is not None and variant.product_id != product.pk:
        return False, "تنوع انتخابی متعلق به این محصول نیست.", None

    stock = variant.stock if variant else product.total_stock
    if stock <= 0:
        return False, "این محصول موجود نیست.", None

    item = cart.items.filter(product=product, variant=variant).first()
    current = item.quantity if item else 0
    if current + quantity > stock:
        return False, f"حداکثر موجودی این کالا {stock} عدد است.", None

    if item:
        item.quantity = current + quantity
        item.save(update_fields=["quantity", "updated_at"])
    else:
        item = CartItem.objects.create(
            cart=cart, product=product, variant=variant, quantity=quantity
        )
    cart.touch()
    logger.info("محصول %s به سبد %s اضافه شد", product.pk, cart.pk)
    return True, "به سبد خرید اضافه شد.", item


def set_quantity(item: CartItem, quantity: int) -> tuple[bool, str]:
    """تغییر تعداد با احترام به موجودی."""
    if quantity <= 0:
        item.delete()
        return True, "حذف شد."
    quantity = min(quantity, 20)
    stock = item.available_stock
    if quantity > stock:
        return False, f"حداکثر موجودی این کالا {stock} عدد است."
    item.quantity = quantity
    item.save(update_fields=["quantity", "updated_at"])
    item.cart.touch()
    return True, "بروزرسانی شد."


def remove_item(item) -> None:
    item.delete()
    item.cart.touch()


def merge_carts(request, user) -> None:
    """پس از ورود: ادغام سبد مهمان با سبد کاربر (همگام‌سازی بین دستگاه‌ها)."""
    session_key = request.session.session_key
    if not session_key:
        return

    guest_cart = Cart.objects.filter(
        session_key=session_key, user__isnull=True, status=Cart.STATUS_ACTIVE
    ).first()
    if not guest_cart or guest_cart.is_empty:
        return

    user_cart, _created = Cart.objects.get_or_create(user=user, status=Cart.STATUS_ACTIVE)

    for item in guest_cart.items.select_related("product", "variant"):
        stock = item.available_stock
        existing = user_cart.items.filter(product=item.product, variant=item.variant).first()
        desired = item.quantity + (existing.quantity if existing else 0)
        quantity = min(desired, stock, 20)
        if quantity <= 0:
            continue
        if existing:
            existing.quantity = quantity
            existing.save(update_fields=["quantity", "updated_at"])
        else:
            item.pk = None
            item.cart = user_cart
            item.quantity = quantity
            item.save()
    guest_cart.delete()
    logger.info("سبد مهمان در سبد کاربر %s ادغام شد", user.pk)


def mark_abandoned_carts(days: int = 3) -> int:
    """سبدهای بی‌تحرک را «رهاشده» علامت می‌زند (برای گزارش‌ها)."""
    threshold = timezone.now() - timezone.timedelta(days=days)
    updated = Cart.objects.filter(
        status=Cart.STATUS_ACTIVE, last_activity__lt=threshold
    ).update(status=Cart.STATUS_ABANDONED)
    return updated
