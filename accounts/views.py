"""ویوهای عمومی حساب کاربری: ثبت‌نام، ورود، تأیید ایمیل، بازیابی رمز."""
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from core.ratelimit import rate_limit

from .forms import LoginForm, RegisterForm, ResetPasswordForm, ResetRequestForm
from .models import EmailToken
from .services import (
    register_user,
    request_password_reset,
    resend_verification,
    reset_password,
    verify_email,
)

User = get_user_model()


@rate_limit("register", limit=5, seconds=600)
@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("panel:panel")

    form = RegisterForm()
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = register_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data.get("first_name", ""),
                last_name=form.cleaned_data.get("last_name", ""),
            )
            messages.success(
                request,
                "ثبت‌نام انجام شد. لطفاً برای فعال‌سازی حساب، ایمیل خود را تأیید کنید.",
            )
            login(request, user)  # ورود اولیه؛ برای خرید نیاز به تأیید ایمیل است
            return redirect("accounts:verify-pending")

    return render(request, "accounts/register.html", {"form": form})


@rate_limit("login", limit=8, seconds=300)
@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("panel:panel")

    form = LoginForm()
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data["email"].lower(),
                password=form.cleaned_data["password"],
            )
            if user is None:
                form.add_error(None, "ایمیل یا رمز عبور اشتباه است.")
            elif not user.is_active:
                form.add_error(None, "حساب شما غیرفعال است. با پشتیبانی تماس بگیرید.")
            else:
                login(request, user)
                if not form.cleaned_data.get("remember"):
                    request.session.set_expiry(0)
                if not user.email_verified:
                    messages.info(request, "برای خرید، ابتدا ایمیل خود را تأیید کنید.")
                    return redirect("accounts:verify-pending")
                messages.success(request, f"خوش آمدید {user.full_name}!")
                return redirect(request.GET.get("next") or "panel:panel")

    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_http_methods(["GET", "POST"])
def logout_view(request):
    if request.method == "POST" or request.headers.get("x-requested-with"):
        logout(request)
        messages.info(request, "از حساب خود خارج شدید.")
    return redirect("accounts:login")


@require_http_methods(["GET"])
def verify_email_view(request, token):
    user = verify_email(token)
    if user:
        messages.success(request, "ایمیل شما با موفقیت تأیید شد. خوش آمدید!")
        if request.user.is_authenticated:
            return redirect("panel:panel")
        return redirect("accounts:login")
    messages.error(request, "لینک تأیید نامعتبر یا منقضی شده است.")
    return redirect("accounts:login")


@require_http_methods(["GET", "POST"])
def verify_pending_view(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if request.user.email_verified:
        return redirect("panel:panel")

    if request.method == "POST":
        if resend_verification(request.user):
            messages.info(request, "ایمیل تأیید جدید برای شما ارسال شد.")
        return redirect("accounts:verify-pending")

    from .services import send_verification_email

    token = (
        EmailToken.objects.filter(
            user=request.user, kind=EmailToken.KIND_VERIFY, used_at__isnull=True
        ).first()
    )
    return render(request, "accounts/verify-pending.html", {"token": token})


@rate_limit("password_reset", limit=4, seconds=600)
@require_http_methods(["GET", "POST"])
def password_reset_request_view(request):
    if request.method == "POST":
        form = ResetRequestForm(request.POST)
        if form.is_valid():
            request_password_reset(form.cleaned_data["email"])
        # حتی اگر ایمیل وجود نداشته باشد همان پیام نمایش می‌شود (جلوگیری از افشا)
        messages.info(
            request, "اگر این ایمیل در سیستم ثبت شده باشد، لینک بازیابی برایتان ارسال شد."
        )
        return redirect("accounts:login")
    return render(request, "accounts/password_reset_request.html", {"form": ResetRequestForm()})


@require_http_methods(["GET", "POST"])
def password_reset_confirm_view(request, token):
    # اعتبارسنجی اولیه برای نمایش فرم
    exists = EmailToken.objects.filter(token=token, kind=EmailToken.KIND_RESET, used_at__isnull=True).exists()
    if not exists:
        messages.error(request, "لینک بازیابی نامعتبر یا منقضی شده است.")
        return redirect("accounts:password-reset")

    if request.method == "POST":
        form = ResetPasswordForm(request.POST)
        if form.is_valid():
            user = reset_password(token, form.cleaned_data["password1"])
            if user:
                messages.success(request, "رمز عبور با موفقیت تغییر کرد. وارد شوید.")
                return redirect("accounts:login")
        return render(request, "accounts/password_reset_confirm.html", {"form": form, "token": token})

    return render(request, "accounts/password_reset_confirm.html",
                  {"form": ResetPasswordForm(), "token": token})
