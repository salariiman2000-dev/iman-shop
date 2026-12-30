"""سرویس ارسال ایمیل با قالب HTML + نسخه متنی و ثبت لاگ."""
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from .models import EmailLog

logger = logging.getLogger("iman.email")
User = get_user_model()


def send_email(to: str, template: str, subject: str, context: dict | None = None,
               log_key: str = "") -> bool:
    """ارسال ایمیل تراکنشی.

    - قالب HTML: notifications/email/<template>.html
    - نسخه متنی: notifications/email/<template>.txt
    - log_key یکتا از ارسال تکراری جلوگیری می‌کند.
    """
    context = dict(context or {})
    context.setdefault("site_name", settings.SITE_NAME)
    context.setdefault("site_url", settings.SITE_URL)
    user = context.get("user")
    user_pk = getattr(user, "pk", None)

    if log_key and EmailLog.objects.filter(log_key=log_key, ok=True).exists():
        logger.debug("ایمیل تکراری %s رد شد", log_key)
        return False

    html_body = render_to_string(f"notifications/email/{template}.html", context)
    text_body = render_to_string(f"notifications/email/{template}.txt", context)

    email = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to],
    )
    email.attach_alternative(html_body, "text/html")

    ok, error = True, ""
    try:
        email.send()
    except Exception as exc:  # خطای SMTP نباید جریان کاربر را قطع کند
        ok, error = False, str(exc)
        logger.exception("خطا در ارسال ایمیل %s به %s", template, to)

    EmailLog.objects.create(
        to_email=to, template=template, subject=subject,
        log_key=log_key, ok=ok, error=error, user_id=user_pk,
    )
    return ok
