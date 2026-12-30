"""تست‌های محصول: قیمت‌گذاری، تنوع، موجودی و امتیاز."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from categories.models import Category
from products.models import (
    AttributeType,
    AttributeValue,
    Product,
    ProductVariant,
    StockChange,
    VariantAttributeValue,
)

User = get_user_model()


def make_category(name="کالای تست"):
    return Category.objects.create(name=name)


class ProductPricingTests(TestCase):
    def setUp(self):
        self.category = make_category()
        self.simple = Product.objects.create(
            name="محصول ساده", price=1_000_000, discount_price=800_000,
            cost_price=600_000, stock=5, category=self.category,
        )
        self.variable = Product.objects.create(
            name="محصول متغیر", price=2_000_000, category=self.category,
            kind=Product.KIND_VARIABLE,
        )

    def test_effective_price_simple(self):
        self.assertEqual(self.simple.effective_price, 800_000)

    def test_discount_percent(self):
        self.assertEqual(self.simple.discount_percent, 20)
        self.simple.discount_price = None
        self.assertEqual(self.simple.discount_percent, 0)

    def test_variant_min_price_sync(self):
        ProductVariant.objects.create(
            product=self.variable, sku="V-1", price=1_500_000, stock=3, is_default=True,
        )
        ProductVariant.objects.create(
            product=self.variable, sku="V-2", price=1_100_000, discount_price=900_000, stock=2,
        )
        self.variable.sync_min_price()
        self.variable.refresh_from_db()
        # کمترین قیمت مؤثر تنوع‌ها = ۹۰۰٬۰۰۰
        self.assertEqual(self.variable.effective_price, 900_000)

    def test_in_stock(self):
        self.assertTrue(self.simple.in_stock)
        self.simple.stock = 0
        self.assertFalse(self.simple.in_stock)

    def test_stock_change_log(self):
        StockChange.log(product=self.simple, delta=-2, reason="order", note="تست")
        change = StockChange.objects.filter(product=self.simple).latest("id")
        self.assertEqual(change.delta, -2)


class VariantAttributesTests(TestCase):
    def test_variant_attributes(self):
        category = make_category("پوشاک")
        color_type = AttributeType.objects.create(title="رنگ", use_in_variants=True)
        blue = AttributeValue.objects.create(type=color_type, value="آبی", color_hex="#0000ff")
        product = Product.objects.create(
            name="تیشرت", price=400_000, category=category, kind=Product.KIND_VARIABLE,
        )
        variant = ProductVariant.objects.create(product=product, sku="T-BLUE", price=450_000, stock=7)
        VariantAttributeValue.objects.create(variant=variant, attribute=color_type, value=blue)
        self.assertEqual(variant.attributes_display, "آبی")
        data = variant.attributes_data
        self.assertEqual(data[0]["value"], "آبی")
        self.assertEqual(data[0]["color_hex"], "#0000ff")

    def test_rating_distribution(self):
        from reviews.models import Review

        _placeholder = User.objects.create_user("rater@example.com", "Pass12345")
        user = _placeholder
        product = Product.objects.create(name="محصول", price=10_000, category=make_category("تست نظرات"), stock=5)
        for rating, count in [(5, 2), (3, 1)]:
            for index in range(count):
                email = f"user{rating}{index}@example.com"
                reviewer = User.objects.create_user(email, "Pass12345")
                review = Review.objects.create(
                    product=product, user=reviewer, rating=rating, body="تست",
                    status=Review.STATUS_APPROVED,
                )
        product.refresh_from_db()
        # توزیع: ۵ ستاره ۲ نظر، ۳ ستاره ۱ نظر
        distribution = {row["stars"]: row for row in product.rating_distribution}
        self.assertEqual(distribution[5]["count"], 2)
        self.assertEqual(distribution[3]["count"], 1)
        self.assertEqual(product.rating_count, 3)
        self.assertEqual(product.rating_avg, Decimal("4.33"))
        del user  # متغیر بی‌استفاده
