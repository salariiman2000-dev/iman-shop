"""تست‌های تخفیف‌ها، کیف پول و وفاداری."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from accounts.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from discounts.models import Coupon, GiftCard, PersonalCoupon
from discounts.services import (
    create_welcome_coupon,
    redeem_gift_card,
    validate_coupon,
    validate_personal_coupon,
)
from loyalty.models import LoyaltyAccount, PointTransaction, Tier
from loyalty.services import earn_points, max_redeem_points, redeem_points, update_tier
from orders.models import Order
from orders.services import place_order
from products.models import Product
from wallet.services import credit_wallet, debit_wallet

User = get_user_model()


def _cart_with_items(user, price=1_000_000, quantity=1):
    category, _ = Category.objects.get_or_create(name="تست تخفیف")
    product = Product.objects.create(name="کالا", price=price, stock=10, category=category)
    cart = Cart.objects.create(user=user)
    CartItem.objects.create(cart=cart, product=product, quantity=quantity)
    return cart, product


class CouponValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("c@example.com", "Pass12345")
        self.cart, self.product = _cart_with_items(self.user, price=2_000_000)
        self.items = list(self.cart.items.all())

    def test_percent_coupon(self):
        coupon = Coupon.objects.create(code="P10", kind="percent", value=10, is_active=True)
        ok, error = validate_coupon(coupon, self.user, self.items)
        self.assertTrue(ok, error)
        self.assertEqual(coupon.discount_amount(2_000_000), 200_000)

    def test_percent_with_max_cap(self):
        coupon = Coupon.objects.create(
            code="P50", kind="percent", value=50, max_discount=100_000, is_active=True,
        )
        self.assertEqual(coupon.discount_amount(2_000_000), 100_000)

    def test_fixed_coupon(self):
        coupon = Coupon.objects.create(code="F100", kind="fixed", value=100_000, is_active=True)
        self.assertEqual(coupon.discount_amount(2_000_000), 100_000)
        # سقف: بیشتر از مبلغ سبد نمی‌شود
        self.assertEqual(coupon.discount_amount(50_000), 50_000)

    def test_min_order_amount(self):
        coupon = Coupon.objects.create(
            code="MIN", kind="percent", value=10, min_order_amount=5_000_000, is_active=True,
        )
        ok, message = validate_coupon(coupon, self.user, self.items)
        self.assertFalse(ok)
        self.assertIn("حداقل", message)

    def test_expired_coupon(self):
        coupon = Coupon.objects.create(
            code="EXP", kind="percent", value=10, is_active=True,
            valid_until=timezone.now() - timezone.timedelta(days=1),
        )
        ok, _message = validate_coupon(coupon, self.user, self.items)
        self.assertFalse(ok)

    def test_usage_limit(self):
        coupon = Coupon.objects.create(
            code="LIM", kind="percent", value=10, is_active=True, usage_limit=2,
        )
        Coupon.objects.filter(pk=coupon.pk).update(used_count=2)
        coupon.refresh_from_db()
        ok, _message = validate_coupon(coupon, self.user, self.items)
        self.assertFalse(ok)

    def test_per_user_limit(self):
        from discounts.models import CouponRedemption

        coupon = Coupon.objects.create(
            code="PER", kind="percent", value=10, is_active=True, per_user_limit=1,
        )
        order = Order.objects.create(user=self.user, number="IM-T1", total=100)
        CouponRedemption.objects.create(coupon=coupon, user=self.user, order=order, amount=10_000)
        ok, _message = validate_coupon(coupon, self.user, self.items)
        self.assertFalse(ok)

    def test_first_purchase_only(self):
        coupon = Coupon.objects.create(
            code="FIRST", kind="percent", value=10, is_active=True, first_purchase_only=True,
        )
        Order.objects.create(
            user=self.user, number="IM-T2", status=Order.STATUS_PAID, total=100,
        )
        ok, _message = validate_coupon(coupon, self.user, self.items)
        self.assertFalse(ok)

    def test_product_restriction(self):
        coupon = Coupon.objects.create(code="RST", kind="percent", value=10, is_active=True)
        other = Product.objects.create(
            name="کالای دیگر", price=500_000, stock=1,
            category=Category.objects.create(name="دسته دیگر"),
        )
        coupon.products.add(other)
        ok, message = validate_coupon(coupon, self.user, self.items)
        self.assertFalse(ok)
        self.assertIn("قابل استفاده نیست", message)


class PersonalCouponTests(TestCase):
    def test_personal_coupon_flow(self):
        user = User.objects.create_user("p@example.com", "Pass12345")
        coupon = create_welcome_coupon(user, percent=15)
        self.assertEqual(coupon.user, user)
        self.assertTrue(coupon.code.startswith("IMAN-"))

        valid, _error = validate_personal_coupon(coupon.code, user, 1_000_000)
        self.assertIsNotNone(valid)
        self.assertEqual(valid.discount_amount(1_000_000), 150_000)  # سقف ۵۰۰٬۰۰۰

        # کاربر دیگر نمی‌تواند استفاده کند
        other = User.objects.create_user("other@example.com", "Pass12345")
        result, message = validate_personal_coupon(coupon.code, other, 1_000_000)
        self.assertIsNone(result)


class GiftCardTests(TestCase):
    def test_redeem_gift_card_credits_wallet(self):
        user = User.objects.create_user("g@example.com", "Pass12345")
        gift = GiftCard.objects.create(code="GIFT-TEST", initial_amount=500_000)
        ok, _message = redeem_gift_card(user, "gift-test")  # بزرگ/کوچک بی‌اثر
        self.assertTrue(ok)
        self.assertEqual(user.wallet_account.balance, 500_000)

        # استفاده دوباره ممکن نیست
        ok, _message = redeem_gift_card(user, "GIFT-TEST")
        self.assertFalse(ok)


class WalletServiceTests(TestCase):
    def test_credit_and_debit(self):
        user = User.objects.create_user("w@example.com", "Pass12345")
        credit_wallet(user=user, amount=300_000, kind="gift_card", description="تست")
        self.assertEqual(user.wallet_account.balance, 300_000)
        transaction = debit_wallet(user=user, amount=100_000, description="خرید")
        self.assertIsNotNone(transaction)
        user.wallet_account.refresh_from_db()
        self.assertEqual(user.wallet_account.balance, 200_000)

        # برداشت بیش از موجودی
        self.assertIsNone(debit_wallet(user=user, amount=999_999, description="ناموفق"))
        self.assertEqual(user.wallet_account.balance, 200_000)


class LoyaltyTests(TestCase):
    def setUp(self):
        Tier.objects.create(name="برنزی", min_spend=0, sort_order=1)
        Tier.objects.create(name="نقره‌ای", min_spend=10_000_000, sort_order=2)
        self.user = User.objects.create_user("l@example.com", "Pass12345")
        self.address = Address.objects.create(
            user=self.user, receiver_name="خریدار", phone="09120000000",
            province="تهران", city="تهران", postal_code="1111111111", line="آدرس",
        )

    def test_earn_points_and_tier_upgrade(self):
        category = Category.objects.create(name="تست وفاداری")
        product = Product.objects.create(name="کالا", price=500_000, stock=25, category=category)
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=product, quantity=20)  # ۱۰ میلیون تومان
        order = place_order(user=self.user, cart=cart, address=self.address,
                            shipping_method="normal")
        earned = earn_points(self.user, order)
        self.assertGreater(earned, 0)
        account = LoyaltyAccount.objects.get(user=self.user)
        self.assertGreaterEqual(account.lifetime_spend, 10_000_000)
        self.assertEqual(account.tier.name, "نقره‌ای")
        self.assertTrue(PointTransaction.objects.filter(account=account).exists())

    def test_redeem_points(self):
        account, _created = LoyaltyAccount.objects.get_or_create(user=self.user)
        account.points = 100
        account.save()
        order = Order.objects.create(user=self.user, number="IM-L1", total=1_000_000)
        value = redeem_points(self.user, 50, order)
        self.assertEqual(value, 50_000)  # ارزش هر امتیاز = ۱٬۰۰۰ تومان
        account.refresh_from_db()
        self.assertEqual(account.points, 50)

    def test_max_redeem_points_respects_percent_limit(self):
        # حداکثر ۲۰٪ مبلغ سفارش
        account, _ = LoyaltyAccount.objects.get_or_create(user=self.user)
        account.points = 1_000
        account.save()
        from core.models import SiteSetting

        settings_obj = SiteSetting.get_settings()
        # ۲۰٪ از ۱٬۰۰۰٬۰۰۰ = ۲۰۰٬۰۰۰ تومان → ۲۰۰ امتیاز با ارزش ۱٬۰۰۰
        allowed = max_redeem_points(1_000_000, self.user)
        self.assertLessEqual(allowed * settings_obj.loyalty_point_value, 200_000)
        self.assertLessEqual(allowed, 1_000)
