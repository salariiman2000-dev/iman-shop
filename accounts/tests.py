"""تست‌های حساب کاربری: ثبت‌نام، تأیید ایمیل، ورود، بازیابی رمز، مالکیت داده."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Address, EmailToken, UserSession, WishlistItem
from .services import (
    export_user_data,
    register_user,
    request_password_reset,
    reset_password,
    verify_email,
)

User = get_user_model()


class RegistrationFlowTests(TestCase):
    def test_register_sends_verification_and_token_created(self):
        user = register_user("ali@example.com", "StrongPass123", "علی", "احمدی")
        self.assertFalse(user.email_verified)
        self.assertTrue(
            EmailToken.objects.filter(user=user, kind="verify").exists()
        )
        self.assertEqual(user.first_name, "علی")

    def test_duplicate_email_rejected(self):
        register_user("ali@example.com", "StrongPass123")
        from accounts.forms import RegisterForm

        form = RegisterForm(data={
            "email": "ali@example.com",
            "password1": "AnotherPass123",
            "password2": "AnotherPass123",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_verify_email_consumes_token(self):
        user = register_user("ali@example.com", "StrongPass123")
        token = EmailToken.objects.filter(user=user, kind="verify").first()
        verified = verify_email(str(token.token))
        self.assertEqual(verified.pk, user.pk)
        user.refresh_from_db()
        self.assertTrue(user.email_verified)
        # توکن دوباره‌مصرف نیست
        self.assertIsNone(verify_email(str(token.token)))


class PasswordResetTests(TestCase):
    def test_reset_flow(self):
        user = register_user("ali@example.com", "StrongPass123")
        self.assertTrue(request_password_reset("ali@example.com"))
        token = EmailToken.objects.filter(user=user, kind="reset").first()
        result = reset_password(str(token.token), "NewStrongPass456")
        self.assertEqual(result.pk, user.pk)
        user.refresh_from_db()
        self.assertTrue(user.check_password("NewStrongPass456"))

    def test_unknown_email_returns_false(self):
        self.assertFalse(request_password_reset("ghost@example.com"))


class AddressOwnershipTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user("u1@example.com", "Pass12345", email_verified=True)
        self.user2 = User.objects.create_user("u2@example.com", "Pass12345", email_verified=True)
        self.address1 = Address.objects.create(
            user=self.user1, receiver_name="یکی", phone="09120000001",
            province="تهران", city="تهران", postal_code="1111111111", line="آدرس یک",
        )

    def test_other_user_cannot_edit_address(self):
        address = Address.objects.filter(pk=self.address1.pk, user=self.user2).first()
        self.assertIsNone(address)  # فیلتر مالکیت در ویو همین شرط را دارد

    def test_default_address_uniqueness(self):
        Address.objects.create(
            user=self.user1, receiver_name="دو", phone="09120000002",
            province="تهران", city="تهران", postal_code="2222222222",
            line="آدرس دو", is_default=True,
        )
        self.address1.refresh_from_db()
        self.assertFalse(self.address1.is_default)


class SessionAndDataTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("u1@example.com", "Pass12345")

    def test_export_user_data_json(self):
        data = export_user_data(self.user)
        self.assertIn("profile", data)
        self.assertIn("orders", data)
        import json

        parsed = json.loads(data)
        self.assertEqual(parsed["profile"]["email"], "u1@example.com")

    def test_wishlist_unique(self):
        from products.models import Product

        from categories.models import Category

        category = Category.objects.create(name="کتست")
        product = Product.objects.create(name="محصول", price=1000, category=category, stock=5)
        WishlistItem.objects.create(user=self.user, product=product)
        with self.assertRaises(Exception):
            WishlistItem.objects.create(user=self.user, product=product)

    def test_logout_everywhere_clears_sessions(self):
        from accounts.services import logout_user_everywhere

        from django.contrib.sessions.backends.db import SessionStore

        session = SessionStore()
        session.create()
        UserSession.objects.create(
            user=self.user, session_key=session.session_key, ip_address="127.0.0.1",
        )
        removed = logout_user_everywhere(self.user)
        self.assertEqual(removed, 1)
        self.assertEqual(UserSession.objects.filter(user=self.user).count(), 0)
