"""ویوهای خبرنامه (اشتراک/تأیید/لغو)."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from core.ratelimit import rate_limit
from notifications.services import send_email

from .models import NewsletterSubscriber


@rate_limit("newsletter", limit=5, seconds=600)
@require_POST
def subscribe(request):
    """عضویت در خبرنامه با تأیید دو مرحله‌ای."""
    from django.core.validators import validate_email
    from django.core.exceptions import ValidationError

    email = (request.POST.get("email") or "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, "ایمیل واردشده معتبر نیست.")
        return redirect(request.META.get("HTTP_REFERER") or "/")

    subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
    if not created and subscriber.unsubscribed_at:
        subscriber.unsubscribed_at = None
        subscriber.save(update_fields=["unsubscribed_at"])

    if not subscriber.is_confirmed:
        send_email(
            to=email,
            template="newsletter_confirm",
            subject="تأیید عضویت در خبرنامه ایمان",
            context={"subscriber": subscriber},
            log_key=f"newsletter_confirm:{email}",
        )
        messages.info(request, "ایمیل تأیید عضویت برای شما ارسال شد.")
    else:
        messages.info(request, "شما قبلاً عضو خبرنامه شده‌اید.")
    return redirect(request.META.get("HTTP_REFERER") or "/")


@require_GET
def confirm(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, token=token)
    if not subscriber.is_confirmed:
        from django.utils import timezone

        subscriber.is_confirmed = True
        subscriber.confirmed_at = timezone.now()
        subscriber.save(update_fields=["is_confirmed", "confirmed_at"])
        send_email(
            to=subscriber.email,
            template="newsletter_welcome",
            subject="به خبرنامه ایمان خوش آمدید",
            context={"subscriber": subscriber},
        )
        messages.success(request, "عضویت شما در خبرنامه تأیید شد.")
    return render(request, "marketing/newsletter_confirmed.html", {})


@require_GET
def unsubscribe(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, token=token)
    from django.utils import timezone

    subscriber.unsubscribed_at = timezone.now()
    subscriber.save(update_fields=["unsubscribed_at"])
    messages.info(request, "اشتراک شما در خبرنامه لغو شد.")
    return redirect("pages:home")
