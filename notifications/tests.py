"""تست ایمیل‌ها: ارسال، لاگ و جلوگیری از تکرار."""
from django.test import TestCase

from notifications.models import EmailLog
from notifications.services import send_email


class SendEmailTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        self.user = get_user_model().objects.create_user("user@example.com", "Pass12345")

    def test_email_logged(self):
        ok = send_email(
            to="user@example.com",
            template="password_changed",
            subject="تست ایمیل",
            context={"user": self.user},
        )
        self.assertTrue(ok)
        self.assertTrue(EmailLog.objects.filter(
            to_email="user@example.com", template="password_changed",
        ).exists())

    def test_log_key_prevents_duplicates(self):
        send_email(
            to="user@example.com", template="password_changed",
            subject="اول", context={"user": self.user}, log_key="unique-key-1",
        )
        send_email(
            to="user@example.com", template="password_changed",
            subject="دوم", context={"user": self.user}, log_key="unique-key-1",
        )
        # فقط یک ایمیل ارسال شده
        self.assertEqual(EmailLog.objects.filter(log_key="unique-key-1").count(), 1)
