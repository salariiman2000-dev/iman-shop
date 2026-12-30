"""تست‌های پرداخت زیبال — با شبیه‌سازی پاسخ درگاه (mock)."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from orders.models import Order
from orders.services import complete_order
from payments.models import Payment
from payments.services import PaymentError, verify_gateway_payment
from payments.zibal import RESULT_MESSAGES, ZibalClient
from products.models import Product

User = get_user_model()


class ZibalClientTests(TestCase):
    @patch.object(ZibalClient, "_post")
    def test_request_payment_success(self, mock_post):
        mock_post.return_value = {"result": 100, "trackId": 12345}
        client = ZibalClient(merchant="zibal")
        response = client.request_payment(
            amount_toman=100_000, callback_url="https://example.com/cb",
            order_number="IM-TEST",
        )
        self.assertEqual(response["trackId"], 12345)
        # مبلغ تومان → ریال (×۱۰)
        self.assertEqual(mock_post.call_args[0][1]["amount"], 1_000_000)

    @patch.object(ZibalClient, "_post")
    def test_request_payment_failure_raises(self, mock_post):
        mock_post.return_value = {"result": 105, "message": "invalid amount"}
        client = ZibalClient()
        with self.assertRaises(Exception) as context:
            client.request_payment(
                amount_toman=0, callback_url="https://x.example/cb", order_number="X",
            )
        self.assertIn("مبلغ", str(context.exception))

    @patch.object(ZibalClient, "_post")
    def test_verify_maps_result_codes(self, mock_post):
        mock_post.return_value = {"result": 203}
        client = ZibalClient()
        response = client.verify_payment("bad-track")
        self.assertEqual(response["result"], 203)

    def test_result_messages_known_codes(self):
        self.assertEqual(RESULT_MESSAGES[100], "با موفقیت تأیید شد")
        self.assertEqual(RESULT_MESSAGES[203], "شناسه پرداخت (trackId) نامعتبر است")


class VerifyFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("payer@example.com", "Pass12345", email_verified=True)
        address = Address.objects.create(
            user=self.user, receiver_name="خریدار", phone="09120000000",
            province="تهران", city="تهران", postal_code="1111111111", line="آدرس",
        )
        category = Category.objects.create(name="تست پرداخت")
        product = Product.objects.create(
            name="کالای پرداخت", price=1_000_000, stock=5, category=category,
        )
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=product, quantity=1)

        from orders.services import place_order

        self.order = place_order(
            user=self.user, cart=cart, address=address, shipping_method="normal",
        )
        self.payment = Payment.objects.create(
            order=self.order, amount=self.order.payable_amount,
            method="zibal", track_id="123456789",
        )

    @patch.object(ZibalClient, "_post")
    def test_successful_verification_completes_order(self, mock_post):
        # مبلغ درگاه به ریال (تومان ×۱۰)
        mock_post.return_value = {
            "result": 100, "paid": 1, "amount": self.payment.amount * 10,
            "status": 1, "refNumber": "REF123", "cardNumber": "6219861012345678",
        }
        payment = verify_gateway_payment("123456789")
        self.assertEqual(payment.status, Payment.STATUS_SUCCESS)
        self.assertEqual(payment.card_masked, "****5678")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.STATUS_PAID)
        # امتیاز وفاداری ثبت شده
        self.assertTrue(self.user.loyalty_account.points > 0)
        # ایمیل موفقیت لاگ شده
        from notifications.models import EmailLog

        self.assertTrue(EmailLog.objects.filter(
            to_email=self.user.email, template="payment_success",
        ).exists())

    @patch.object(ZibalClient, "_post")
    def test_amount_mismatch_rejected(self, mock_post):
        mock_post.return_value = {
            "result": 100, "paid": 1, "amount": 999, "status": 1,
            "refNumber": "REF",
        }
        payment = verify_gateway_payment("123456789")
        self.assertEqual(payment.status, Payment.STATUS_FAILED)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.STATUS_PENDING_PAYMENT)

    @patch.object(ZibalClient, "_post")
    def test_verify_is_idempotent(self, mock_post):
        mock_post.return_value = {
            "result": 100, "paid": 1, "amount": self.payment.amount * 10,
            "status": 1, "refNumber": "REF123",
        }
        first = verify_gateway_payment("123456789")
        points_after_first = self.user.loyalty_account.points
        self.user.loyalty_account.refresh_from_db()

        second = verify_gateway_payment("123456789")
        self.assertEqual(first.pk, second.pk)
        # امتیاز فقط یک‌بار اعطا شده (verify دوم تکراری است)
        self.user.loyalty_account.refresh_from_db()
        self.assertEqual(self.user.loyalty_account.points, points_after_first)

    def test_unknown_track_id_raises(self):
        with self.assertRaises(PaymentError):
            verify_gateway_payment("ghost-id")

    @patch.object(ZibalClient, "_post")
    def test_user_canceled_payment_marks_canceled(self, mock_post):
        mock_post.return_value = {"result": 202, "status": 2}
        payment = verify_gateway_payment("123456789")
        self.assertEqual(payment.status, Payment.STATUS_CANCELED)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.STATUS_PENDING_PAYMENT)
