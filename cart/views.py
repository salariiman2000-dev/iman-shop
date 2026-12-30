"""ویوهای سبد خرید."""
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from core.ratelimit import rate_limit
from core.utils.text import to_english_digits
from products.models import Product, ProductVariant

from .services import add_item, get_or_create_cart, remove_item, set_quantity


def _to_int(value, default=1) -> int:
    try:
        return int(to_english_digits(str(value or "")).strip() or default)
    except ValueError:
        return default


def _totals(request, cart) -> dict:
    from orders.pricing import estimate_cart

    totals = estimate_cart(cart, request.user if request.user.is_authenticated else None)
    return {
        "cart_count": cart.total_quantity,
        "subtotal": totals.subtotal,
        "discount": totals.discount_amount,
        "tax": totals.tax_amount,
        "shipping": totals.shipping_cost,
        "total": totals.total,
    }


def _respond(request, data: dict, status: int = 200):
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse(data, status=status)
    if data.get("message"):
        (messages.success if data.get("ok") else messages.error)(request, data["message"])
    return redirect("cart:view")


@require_GET
def cart_view(request):
    """صفحه سبد خرید."""
    cart = get_or_create_cart(request)
    items = list(
        cart.items.select_related("product", "variant")
        .prefetch_related("product__images")
    )
    from orders.pricing import estimate_cart

    totals = estimate_cart(cart, request.user if request.user.is_authenticated else None)
    return render(request, "cart/cart.html", {
        "cart": cart,
        "items": items,
        "totals": totals,
    })


@rate_limit("cart_add", limit=30, seconds=60)
@require_POST
def cart_add(request):
    """افزودن به سبد — قیمت و موجودی فقط سمت سرور بررسی می‌شود."""
    product = Product.objects.filter(pk=_to_int(request.POST.get("product_id"), 0),
                                     is_active=True).first()
    if product is None:
        return _respond(request, {"ok": False, "error": "محصول یافت نشد."}, 404)

    variant = None
    variant_id = _to_int(request.POST.get("variant_id"), 0)
    if variant_id:
        variant = product.variants.filter(pk=variant_id).first()

    cart = get_or_create_cart(request)
    ok, message, _item = add_item(cart, product, variant,
                                  _to_int(request.POST.get("quantity"), 1))
    return _respond(request, {**_totals(request, cart), "ok": ok, "message": message},
                    status=200 if ok else 400)


@require_POST
def cart_update(request):
    """تغییر تعداد یک قلم سبد."""
    cart = get_or_create_cart(request)
    item = cart.items.select_related("product", "variant") \
        .filter(pk=_to_int(request.POST.get("item_id"), 0)).first()
    if item is None:
        return _respond(request, {"ok": False, "error": "قلم سبد یافت نشد."}, 404)

    ok, message = set_quantity(item, _to_int(request.POST.get("quantity"), 1))
    return _respond(
        request,
        {**_totals(request, cart), "ok": ok, "message": message,
         "line_total": item.line_total if ok else None},
        status=200 if ok else 400,
    )


@require_POST
def cart_remove(request):
    """حذف قلم از سبد."""
    cart = get_or_create_cart(request)
    item = cart.items.filter(pk=_to_int(request.POST.get("item_id"), 0)).first()
    if item is None:
        return _respond(request, {"ok": False, "error": "قلم سبد یافت نشد."}, 404)
    remove_item(item)
    return _respond(request, {**_totals(request, cart), "ok": True, "message": "حذف شد."})


@rate_limit("cart_coupon", limit=10, seconds=60)
@require_POST
def cart_coupon(request):
    """اعمال/حذف کد تخفیف روی سبد."""
    from discounts.services import apply_coupon_to_cart

    cart = get_or_create_cart(request)
    code = (request.POST.get("code") or "").strip()
    ok, message = apply_coupon_to_cart(cart, code)
    return _respond(
        request, {**_totals(request, cart), "ok": ok, "message": message},
        status=200 if ok else 400,
    )
