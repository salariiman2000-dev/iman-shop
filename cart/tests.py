"""تست‌های سبد خرید: افزودن، محدودیت موجودی، ادغام و کد تخفیف."""
from django.contrib.auth import get_user_model
from django.test import TestCase, RequestFactory

from cart.models import Cart, CartItem
from cart.services import add_item, merge_carts, set_quantity
from categories.models import Category
from products.models import Product

User = get_user_model()


def make_product(name, price, stock, discount=None):
    category, _ = Category.objects.get_or_create(name="تست")
    return Product.objects.create(
        name=name, price=price, discount_price=discount, stock=stock,
        category=category,
    )


class CartItemTests(TestCase):
    def setUp(self):
        self.product = make_product("محصول", 100_000, 3)
        self.cart = Cart.objects.create()

    def test_add_item(self):
        ok, _message, item = add_item(self.cart, self.product, None, 2)
        self.assertTrue(ok)
        self.assertEqual(item.quantity, 2)

    def test_add_more_than_stock_rejected(self):
        ok, message, _item = add_item(self.cart, self.product, None, 5)
        self.assertFalse(ok)
        self.assertIn("موجودی", message)

    def test_quantity_capped(self):
        add_item(self.cart, self.product, None, 2)
        ok, _message, _item = add_item(self.cart, self.product, None, 2)  # جمع = ۴ > موجودی ۳
        self.assertFalse(ok)

    def test_set_quantity_zero_removes(self):
        _, _, item = add_item(self.cart, self.product, None, 1)
        ok, _ = set_quantity(item, 0)
        self.assertTrue(ok)
        self.assertEqual(self.cart.items.count(), 0)


class CartMergeTests(TestCase):
    def test_guest_cart_merges_into_user_cart(self):
        from django.contrib.sessions.backends.db import SessionStore
        from django.contrib.auth import user_logged_in

        user = User.objects.create_user("merge@example.com", "Pass12345")
        product = make_product("کالای ادغام", 50_000, 10)

        session = SessionStore()
        session.create()

        guest_cart = Cart.objects.create(session_key=session.session_key)
        CartItem.objects.create(cart=guest_cart, product=product, quantity=2)

        factory = RequestFactory()
        request = factory.post("/accounts/login/")
        request.session = session
        request.user = user
        user_logged_in.send(sender=None, request=request, user=user)

        user_cart = Cart.objects.filter(user=user, status="active").first()
        self.assertIsNotNone(user_cart)
        self.assertEqual(user_cart.items.count(), 1)
        self.assertEqual(user_cart.items.first().quantity, 2)
        self.assertFalse(Cart.objects.filter(pk=guest_cart.pk).exists())


class CartCouponTests(TestCase):
    def test_apply_coupon(self):
        from discounts.models import Coupon

        product = make_product("کالای تخفیف", 1_000_000, 5)
        cart = Cart.objects.create()
        CartItem.objects.create(cart=cart, product=product, quantity=2)
        Coupon.objects.create(code="TEST10", kind="percent", value=10,
                              is_active=True, per_user_limit=1)

        from cart.views import cart_coupon  # noqa: F401 — موجود بودن ویو
        from discounts.services import apply_coupon_to_cart

        ok, _message = apply_coupon_to_cart(cart, "test10")
        self.assertTrue(ok)
        self.assertEqual(cart.coupon.code, "TEST10")

        ok, message = apply_coupon_to_cart(cart, "WRONGCODE")
        self.assertFalse(ok)

        # حذف کد
        ok, _ = apply_coupon_to_cart(cart, "")
        self.assertTrue(ok)
        self.assertIsNone(cart.coupon)
