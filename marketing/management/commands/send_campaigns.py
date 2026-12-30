"""ارسال کمپین‌های ایمیلی زمان‌بندی‌شده.

اجرا (برای cron هر ۵ دقیقه):
    python manage.py send_campaigns
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from notifications.services import send_email
from ...models import Campaign


class Command(BaseCommand):
    help = "ارسال کمپین‌های ایمیلی که زمانشان رسیده است (برای cron)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="فقط نمایش، بدون ارسال")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        due = Campaign.objects.filter(status=Campaign.STATUS_SCHEDULED,
                                      scheduled_at__lte=timezone.now())
        for campaign in due:
            if dry_run:
                self.stdout.write(f"[آزمایشی] {campaign.name}: "
                                  f"{len(campaign.recipients())} مخاطب")
                continue

            campaign.status = Campaign.STATUS_SENDING
            campaign.save(update_fields=["status", "updated_at"])
            recipients = campaign.recipients()
            campaign.recipients_count = len(recipients)
            campaign.save(update_fields=["recipients_count"])

            sent = 0
            for email in recipients:
                ok = send_email(
                    to=email,
                    template="campaign",
                    subject=campaign.subject,
                    context={"content": campaign.body, "campaign": campaign,
                             "subscriber_token": _token_for(email)},
                    log_key=f"campaign:{campaign.pk}:{email}",
                )
                sent += 1 if ok else 0

            campaign.status = Campaign.STATUS_SENT
            campaign.sent_at = timezone.now()
            campaign.sent_count = sent
            campaign.save(update_fields=["status", "sent_at", "sent_count"])
            self.stdout.write(self.style.SUCCESS(
                f"کمپین «{campaign.name}» برای {sent} از {len(recipients)} مخاطب ارسال شد."
            ))


def _token_for(email: str) -> str:
    from marketing.models import NewsletterSubscriber

    subscriber = NewsletterSubscriber.objects.filter(email=email).first()
    return subscriber.token if subscriber else ""
