"""یادآوری ایمیلی سبد خرید رهاشده.

اجرا (برای cron هر ساعت):
    python manage.py remind_abandoned_carts --hours=24 --max=30
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from notifications.services import send_email


class Command(BaseCommand):
    help = "ارسال ایمیل یادآوری برای سبدهای خرید رهاشده (فقط ایمیل، بدون پیامک)."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24,
                            help="سبدهایی که این مدت بی‌تحرک مانده‌اند")
        parser.add_argument("--max", type=int, default=30,
                            help="حداکثر تعداد ایمیل در هر اجرا")
        parser.add_argument("--again-after-days", type=int, default=7,
                            help="حداقل فاصله بین دو یادآوری برای یک سبد")

    def handle(self, *args, **options):
        from cart.models import Cart

        hours = options["hours"]
        max_send = options["max"]
        again_after = timedelta(days=options["again_after_days"])

        threshold = timezone.now() - timedelta(hours=hours)
        carts = (
            Cart.objects.filter(status=Cart.STATUS_ACTIVE, user__isnull=False,
                                last_activity__lt=threshold,
                                user__email_verified=True, user__is_active=True)
            .prefetch_related("items__product__images")
            .select_related("user")
        )
        if again_after:
            carts = carts.filter(
                models_or(reminded_at__isnull=True, reminded_at__lt=timezone.now() - again_after)
            )

        sent = 0
        for cart in carts:
            if sent >= max_send:
                break
            if cart.is_empty:
                continue
            items = [
                {"name": item.product.name, "quantity": item.quantity,
                 "price": item.unit_price}
                for item in cart.items.select_related("product")[:6]
            ]
            ok = send_email(
                to=cart.user.email,
                template="abandoned_cart",
                subject="سبد خرید شما منتظرتان است 🛒",
                context={"user": cart.user, "items": items,
                         "subtotal": sum(i["price"] * i["quantity"] for i in items)},
                log_key=f"abandoned:{cart.pk}:{timezone.now():%Y%m%d}",
            )
            cart.reminded_at = timezone.now()
            cart.reminder_count += 1
            cart.save(update_fields=["reminded_at", "reminder_count"])
            sent += 1 if ok else 0

        self.stdout.write(self.style.SUCCESS(f"{sent} ایمیل یادآوری ارسال شد."))


def models_or(*conditions):
    from django.db.models import Q

    result = Q()
    for condition in conditions:
        result |= Q(**condition)
    return result
