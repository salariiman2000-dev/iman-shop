"""منطق تجاری حساب کاربری (جداسازی از ویوها)."""
import json
import logging

from django.contrib.auth import get_user_model, login, logout
from django.utils import timezone

from notifications.services import send_email

from .models import AccountDeletionRequest, EmailToken

User = get_user_model()
logger = logging.getLogger("iman.accounts")


# ----------------------------------------------------------------------------
# ثبت‌نام و تأیید ایمیل
# ----------------------------------------------------------------------------
def register_user(email: str, password: str, first_name: str = "", last_name: str = "") -> User:
    """ایجاد کاربر جدید و ارسال ایمیل تأیید."""
    user = User.objects.create_user(
        email=email.lower(), password=password,
        first_name=first_name, last_name=last_name,
    )
    send_verification_email(user)
    logger.info("ثبت‌نام کاربر جدید %s", user.email)
    return user


def send_verification_email(user: User) -> EmailToken:
    """ارسال ایمیل تأیید ایمیل."""
    token = EmailToken.issue(user, EmailToken.KIND_VERIFY, minutes=60 * 24)
    send_email(
        to=user.email,
        template="verify_email",
        subject="تأیید ایمیل فروشگاه ایمان",
        context={"user": user, "token": token.token},
        log_key=f"verify_email:{user.pk}",
    )
    return token


def verify_email(token_str: str):
    """تأیید ایمیل با توکن؛ در صورت موفقیت کاربر برمی‌گردد."""
    token = EmailToken.consume(token_str, EmailToken.KIND_VERIFY)
    if token is None:
        return None
    user = token.user
    user.email_verified = True
    user.save(update_fields=["email_verified"])
    logger.info("ایمیل %s تأیید شد", user.email)
    return user


def resend_verification(user: User) -> bool:
    """ارسال مجدد ایمیل تأیید (اگر قبلاً تأیید نشده باشد)."""
    if user.email_verified:
        return False
    send_verification_email(user)
    return True


# ----------------------------------------------------------------------------
# بازیابی رمز عبور
# ----------------------------------------------------------------------------
def request_password_reset(email: str) -> bool:
    """ایجاد توکن بازیابی و ارسال ایمیل. وجود کاربر افشا نمی‌شود."""
    user = User.objects.filter(email=email.lower(), is_active=True).first()
    if user is None:
        logger.info("درخواست بازیابی برای ایمیل ناشناس: %s", email)
        return False
    token = EmailToken.issue(user, EmailToken.KIND_RESET, minutes=60 * 2)
    send_email(
        to=user.email,
        template="reset_password",
        subject="بازیابی رمز عبور فروشگاه ایمان",
        context={"user": user, "token": token.token},
        log_key=f"reset_password:{user.pk}:{token.token}",
    )
    return True


def reset_password(token_str: str, new_password: str):
    """تعیین رمز جدید با توکن معتبر."""
    token = EmailToken.consume(token_str, EmailToken.KIND_RESET)
    if token is None:
        return None
    user = token.user
    user.set_password(new_password)
    user.save(update_fields=["password"])
    # خروج از همه دستگاه‌ها پس از تغییر رمز
    logout_user_everywhere(user)
    send_email(
        to=user.email,
        template="password_changed",
        subject="رمز عبور شما تغییر کرد",
        context={"user": user},
    )
    logger.info("رمز عبور %s بازیابی شد", user.email)
    return user


# ----------------------------------------------------------------------------
# نشست‌ها
# ----------------------------------------------------------------------------
def register_session(request, user: User) -> None:
    """ثبت نشست جدید پس از ورود + ادغام سبد خرید."""
    from accounts.models import UserSession

    if request.session.session_key:
        UserSession.objects.update_or_create(
            session_key=request.session.session_key,
            defaults={
                "user": user,
                "user_agent": (request.META.get("HTTP_USER_AGENT", "") or "")[:300],
                "ip_address": request.META.get("REMOTE_ADDR"),
                "last_activity": timezone.now(),
            },
        )
    # ادغام سبد مهمان با سبد کاربر
    try:
        from cart.services import merge_carts

        merge_carts(request, user)
    except Exception:
        logger.exception("خطا در ادغام سبد خرید هنگام ورود")


def logout_user_everywhere(user: User) -> int:
    """خروج کاربر از همه دستگاه‌ها."""
    from accounts.models import UserSession

    keys = list(user.sessions.values_list("session_key", flat=True))
    if keys:
        from django.contrib.sessions.models import Session

        deleted, _ = Session.objects.filter(session_key__in=keys).delete()
        user.sessions.all().delete()
        logger.info("خروج %s از %s دستگاه", user.email, len(keys))
        return len(keys)
    return 0


# ----------------------------------------------------------------------------
# درخواست حذف حساب و خروجی اطلاعات
# ----------------------------------------------------------------------------
def request_account_deletion(user: User, reason: str = "") -> AccountDeletionRequest:
    """ثبت درخواست حذف اطلاعات حساب."""
    request_obj, _ = AccountDeletionRequest.objects.update_or_create(
        user=user, defaults={"reason": reason, "status": AccountDeletionRequest.STATUS_PENDING}
    )
    send_email(
        to=user.email,
        template="account_deletion_requested",
        subject="درخواست حذف حساب شما ثبت شد",
        context={"user": user},
    )
    logger.info("درخواست حذف حساب از %s", user.email)
    return request_obj


def export_user_data(user: User) -> str:
    """خروجی کامل اطلاعات کاربر به JSON."""
    data = {
        "profile": {
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "phone": user.phone,
            "date_joined": user.date_joined.isoformat(),
        },
        "addresses": [
            {
                "title": a.title, "receiver": a.receiver_name, "phone": a.phone,
                "province": a.province, "city": a.city,
                "postal_code": a.postal_code, "line": a.line,
            }
            for a in user.addresses.all()
        ],
        "orders": [
            {
                "number": o.number, "status": o.get_status_display(),
                "total": str(o.total), "created": o.created_at.isoformat(),
                "items": [
                    {"name": i.name, "quantity": i.quantity, "price": str(i.unit_price)}
                    for i in o.items.all()
                ],
            }
            for o in user.orders.prefetch_related("items").order_by("-created_at")
        ],
        "reviews": [
            {"product": r.product.name, "rating": r.rating, "body": r.body, "created": r.created_at.isoformat()}
            for r in user.reviews.select_related("product")
        ],
        "wishlist": [p.name for p in user.wishlist.select_related("product").values_list("product__name", flat=True)]
        if user.wishlist.exists() else [],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def anonymize_user(user: User) -> None:
    """حذف اطلاعات شخصی کاربر؛ سفارش‌ها به‌صورت بی‌نام برای صورت‌حساب باقی می‌مانند."""
    user.email = f"deleted_{user.pk}@deleted.local"
    user.first_name = ""
    user.last_name = ""
    user.phone = ""
    user.is_active = False
    user.email_verified = False
    user.save()
    user.addresses.all().delete()
    user.wishlist.all().delete()
    user.recently_viewed.all().delete()
    logger.info("کاربر %s بی‌نام شد", user.pk)
