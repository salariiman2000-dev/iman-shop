"""تست پشتیبانی و چت: تیکت، وضعیت اپراتور، پیام چت."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from chat.models import ChatMessage, ChatSession
from support.models import CannedResponse, OperatorProfile, Ticket, TicketMessage

User = get_user_model()


class TicketTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("t@example.com", "Pass12345", email_verified=True)

    def test_ticket_creation_with_message(self):
        ticket = Ticket.objects.create(
            user=self.user, subject="مشکل ارسال", category="order",
        )
        TicketMessage.objects.create(
            ticket=ticket, sender=self.user, body="سفارشم نرسیده است",
        )
        self.assertTrue(ticket.code.startswith("TK-"))
        self.assertEqual(ticket.messages.count(), 1)

    def test_canned_response(self):
        canned = CannedResponse.objects.create(
            title="سلام", body="سلام، وقت بخیر", category="general",
        )
        self.assertEqual(str(canned), "سلام")


class OperatorAndChatTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("c@example.com", "Pass12345", email_verified=True)
        self.operator_user = User.objects.create_user(
            "op@example.com", "Pass12345", is_staff=True, email_verified=True,
        )
        self.operator = OperatorProfile.objects.create(user=self.operator_user, is_online=True)

    def test_operator_online_count(self):
        self.assertEqual(OperatorProfile.online_count(), 1)

    def test_chat_session_and_messages(self):
        from chat.services import push_message

        session = ChatSession.objects.create(user=self.user, order=None)
        message_user = push_message(session, self.user, "سلام")
        # کاربر پیام فرستاد اما هنوز اپراتوری ندارد
        self.assertFalse(message_user.is_from_operator)

        # اتصال اپراتور و پاسخ
        session.operator = self.operator_user
        session.status = ChatSession.STATUS_OPEN
        session.save()
        message_op = push_message(
            session, self.operator_user, "سلام، چطور می‌توانم کمک کنم؟",
        )
        self.assertEqual(session.status, ChatSession.STATUS_OPEN)
        self.assertTrue(message_op.is_from_operator)
        data = message_op.as_dict()
        self.assertEqual(data["text"], "سلام، چطور می‌توانم کمک کنم؟")
        self.assertTrue(data["operator"])
