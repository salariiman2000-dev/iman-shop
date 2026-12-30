"""ویوهای داشبورد کاربر (پنل شخصی)."""
from django.contrib import messages
from django.contrib.auth import get_user_model, mixins
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import AccountDeletionRequest, Address, RecentlyViewed, UserSession, WishlistItem
from accounts.services import export_user_data, logout_user_everywhere, request_account_deletion
from core.utils.text import to_english_digits

from .forms import AddressForm, ProfileForm

User = get_user_model()


class PanelMixin(mixins.LoginRequiredMixin):
    """میزبان مشترک صفحات پنل کاربر."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.email_verified:
            messages.info(request, "برای دسترسی به پنل، ابتدا ایمیل خود را تأیید کنید.")
            return redirect("accounts:verify-pending")
        return super().dispatch(request, *args, **kwargs)


def panel_home(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if not request.user.email_verified:
        return redirect("accounts:verify-pending")

    orders = request.user.orders.order_by("-created_at")
    from loyalty.services import get_account as get_loyalty_account
    from wallet.services import get_account as get_wallet_account

    context = {
        "orders_count": orders.count(),
        "recent_orders": orders.prefetch_related("items")[:4],
        "wishlist_count": request.user.wishlist.count(),
        "wallet_balance": get_wallet_account(request.user).balance,
        "loyalty_points": get_loyalty_account(request.user).points,
    }
    return render(request, "accounts/panel/home.html", context)


@require_http_methods(["GET", "POST"])
def profile_view(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    form = ProfileForm(instance=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "اطلاعات پروفایل بروزرسانی شد.")
            return redirect("panel:panel-profile")

    return render(request, "accounts/panel/profile.html", {"form": form})


@require_http_methods(["GET", "POST"])
def change_password_view(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    if request.method == "POST":
        old = request.POST.get("old_password", "")
        new1 = request.POST.get("new_password1", "")
        new2 = request.POST.get("new_password2", "")
        valid = True
        if not request.user.check_password(old):
            messages.error(request, "رمز عبور فعلی اشتباه است.")
            valid = False
        if new1 != new2:
            messages.error(request, "رمزهای جدید یکسان نیستند.")
            valid = False
        if valid:
            from django.contrib.auth.password_validation import validate_password

            try:
                validate_password(new1, request.user)
            except Exception as errs:
                for err in errs:
                    messages.error(request, str(err))
                valid = False
        if valid:
            request.user.set_password(new1)
            request.user.save(update_fields=["password"])
            from django.contrib.auth import update_session_auth_hash

            update_session_auth_hash(request, request.user)
            from notifications.services import send_email

            send_email(
                to=request.user.email, template="password_changed",
                subject="رمز عبور شما تغییر کرد", context={"user": request.user},
            )
            messages.success(request, "رمز عبور با موفقیت تغییر کرد.")
            return redirect("panel:panel-profile")
        return redirect("panel:panel-password")

    return render(request, "accounts/panel/password.html")


# ----------------------------------------------------------------------------
# آدرس‌ها
# ----------------------------------------------------------------------------
def address_list(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    return render(request, "accounts/panel/addresses.html",
                  {"addresses": request.user.addresses.all()})


def address_create(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    form = AddressForm()
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, "آدرس جدید ثبت شد.")
            return redirect("panel:panel-addresses")

    return render(request, "accounts/panel/address_form.html",
                  {"form": form, "title": "افزودن آدرس جدید"})


def address_edit(request, pk):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    address = get_object_or_404(Address, pk=pk, user=request.user)  # فقط آدرس خود کاربر
    form = AddressForm(instance=address)
    if request.method == "POST":
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, "آدرس بروزرسانی شد.")
            return redirect("panel:panel-addresses")

    return render(request, "accounts/panel/address_form.html",
                  {"form": form, "title": "ویرایش آدرس", "address": address})


@require_POST
def address_delete(request, pk):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.delete()
    messages.success(request, "آدرس حذف شد.")
    return redirect("panel:panel-addresses")


# ----------------------------------------------------------------------------
# نشست‌ها و دستگاه‌ها
# ----------------------------------------------------------------------------
def session_list(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    sessions = request.user.sessions.all()
    for item in sessions:
        item.is_current = item.session_key == request.session.session_key
    return render(request, "accounts/panel/sessions.html", {"sessions": sessions})


@require_POST
def session_logout(request, pk):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    item = get_object_or_404(UserSession, pk=pk, user=request.user)
    if item.session_key != request.session.session_key:
        from django.contrib.sessions.models import Session

        Session.objects.filter(session_key=item.session_key).delete()
        item.delete()
        messages.success(request, "از آن دستگاه خارج شدید.")
    return redirect("panel:panel-sessions")


@require_POST
def session_logout_others(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    current = request.session.session_key
    others = request.user.sessions.exclude(session_key=current)
    from django.contrib.sessions.models import Session

    Session.objects.filter(
        session_key__in=list(others.values_list("session_key", flat=True))
    ).delete()
    others.delete()
    messages.success(request, "از سایر دستگاه‌ها خارج شدید.")
    return redirect("panel:panel-sessions")


# ----------------------------------------------------------------------------
# علاقه‌مندی‌ها و بازدیدهای اخیر
# ----------------------------------------------------------------------------
def wishlist_list(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    items = (
        request.user.wishlist.select_related("product")
        .prefetch_related("product__images")[:60]
    )
    return render(request, "accounts/panel/wishlist.html", {"items": items})


@require_POST
def wishlist_toggle(request, product_id):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    from products.models import Product

    product = get_object_or_404(Product, pk=product_id, is_active=True)
    item = request.user.wishlist.filter(product=product).first()
    if item:
        item.delete()
        added = False
    else:
        WishlistItem.objects.create(user=request.user, product=product)
        added = True

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        from django.http import JsonResponse

        return JsonResponse({"ok": True, "added": added})
    return redirect(request.META.get("HTTP_REFERER") or "panel:panel-wishlist")


def recently_viewed_list(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    items = (
        request.user.recently_viewed.select_related("product")
        .prefetch_related("product__images")[:24]
    )
    return render(request, "accounts/panel/recent.html", {"items": items})


# ----------------------------------------------------------------------------
# خروجی اطلاعات و حذف حساب
# ----------------------------------------------------------------------------
def export_data(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    data = export_user_data(request.user)
    response = HttpResponse(data, content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="iman-account-data.json"'
    return response


@require_http_methods(["GET", "POST"])
def delete_account(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    if request.method == "POST":
        confirmed = request.POST.get("confirm") == "on"
        if confirmed:
            reason = request.POST.get("reason", "")
            request_account_deletion(request.user, reason)
            return render(request, "accounts/panel/delete_requested.html")
        messages.error(request, "برای تأیید درخواست، تیک مربوطه را بزنید.")

    existing = AccountDeletionRequest.objects.filter(user=request.user).first()
    return render(request, "accounts/panel/delete.html", {"existing": existing})
