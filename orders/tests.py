"""تست‌های سفارش: ثبت، محاسبات مالی، کسر موجودی، لغو و بازگشت."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Address
from cart.models import Cart, CartItem
from categories.models import Category
from discounts.models import Coupon
from orders.models import Order
from orders.pricing import calculate_totals
from orders.services import PlaceOrderError, cancel_order, place_order
from products.models import Product

User = get_user_model()


class OrderPlacementTests(TestCase):
    def setUp(self):
        from core.models import SiteSetting

        self.settings_obj = SiteSetting.get_settings()
        self.user = User.objects.create_user("buyer@example.com", "Pass12345", email_verified=True)
        self.address = Address.objects.create(
            user=self.user, receiver_name="خریدار", phone="09120000000",
            province="تهران", city="تهران", postal_code="1111111111", line="خیابان تست",
        )
        self.category = Category.objects.create(name="تست سفارش")
        self.product = Product.objects.create(
            name="کالای سفارش", price=1_000_000, discount_price=900_000,
            cost_price=500_000, stock=10, category=self.category,
        )
        self.cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=self.cart, product=self.product, quantity=2)

    def test_totals_computed_server_side(self):
        items = list(self.cart.items.all())
        totals = calculate_totals(
            items, coupon=None, user=self.user, shipping_method="normal",
        )
        # اقلام: ۹۰۰٬۰۰۰ × ۲ = ۱٬۸۰۰٬۰۰۰
        self.assertEqual(totals.subtotal, 1_800_000)
        # مالیات ۱۰٪ = ۱۸۰٬۰۰۰
        self.assertEqual(totals.tax_amount, 180_000)
        # ارسال رایگان (بالاتر از آستانه پیش‌فرض ۵ میلیون؟ نه؛ ۱.۸ میلیون → هزینه ارسال)
        self.assertEqual(totals.shipping_cost, self.settings_obj.shipping_cost)
        self.assertEqual(
            totals.total, 1_800_000 + 180_000 + self.settings_obj.shipping_cost,
        )

    def test_place_order_decrements_stock_and_creates_snapshot(self):
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            shipping_method="normal", note="",
        )
        self.assertEqual(order.status, Order.STATUS_PENDING_PAYMENT)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)
        item = order.items.first()
        # Snapshot قیمت
        self.assertEqual(item.unit_price, 900_000)
        self.assertEqual(item.unit_price_before_discount, 1_000_000)
        self.assertEqual(item.name, "کالای سفارش")
        # سبد به سفارش تبدیل شده و خالی شده است
        self.cart.refresh_from_db()
        self.assertEqual(self.cart.status, "converted")
        self.assertEqual(self.cart.items.count(), 0)

    def test_insufficient_stock_raises(self):
        self.product.stock = 0
        self.product.save()
        with self.assertRaises(PlaceOrderError):
            place_order(
                user=self.user, cart=self.cart, address=self.address,
                shipping_method="normal",
            )

    def test_coupon_applied_at_order(self):
        coupon = Coupon.objects.create(
            code="ORDER10", kind="percent", value=10, is_active=True,
            per_user_limit=1,
        )
        items = list(self.cart.items.all())
        totals = calculate_totals(items, coupon=coupon, user=self.user,
                                  shipping_method="normal")
        self.assertEqual(totals.discount_amount, 180_000)  # ۱۰٪ از ۱٬۸۰۰٬۰۰۰

    def test_cancel_restores_stock_and_history(self):
        order = place_order(
            user=self.user, cart=self.cart, address=self.address,
            shipping_method="normal",
        )
        cancel_order(order, by=self.user)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_CANCELED)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 10)
        self.assertTrue(order.status_history.filter(to_status="canceled").exists())
