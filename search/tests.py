"""تست جستجو: نرمال‌سازی، مترادف، پیشنهاد و جستجوی تصویری."""
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image, ImageDraw

from categories.models import Category
from products.models import Product
from search.models import SearchSynonym
from search.services import (
    apply_search_query,
    expand_query,
    search_by_image,
    suggest_correction,
    suggest_products,
)


def _product(name, price=100_000):
    category, _ = Category.objects.get_or_create(name="تست جستجو")
    return Product.objects.create(name=name, price=price, stock=3, category=category)


def _image_file(color=(200, 30, 30), name="test.png", vertical=False):
    """تصویر گرادیانی؛ پارامتر vertical جهت گرادیان را تغییر می‌دهد (ساختار متفاوت)."""
    img = Image.new("RGB", (200, 200))
    draw = ImageDraw.Draw(img)
    base_r, base_g, base_b = color
    for position in range(200):
        shade = int(255 * position / 199)
        pixel = ((base_r + shade) % 256, (base_g + shade // 2) % 256, (base_b + shade) % 256)
        if vertical:
            draw.line([(0, position), (200, position)], fill=pixel)
        else:
            draw.line([(position, 0), (position, 200)], fill=pixel)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class QueryProcessingTests(TestCase):
    def test_synonym_expansion(self):
        SearchSynonym.objects.create(source="گوشی", target="موبایل")
        variants = expand_query("گوشی سامسونگ")
        self.assertTrue(any("موبایل" in variant for variant in variants))

    def test_arabic_chars_normalized(self):
        _product("كیف چرمی")  # با «ك» عربی
        results = apply_search_query(Product.objects.all(), "کیف")
        self.assertIn("كیف چرمی", [product.name for product in results])


class SuggestTests(TestCase):
    def test_suggest_products(self):
        _product("گوشی سامسونگ مدل A")
        _product("گوشی شیائومی مدل B")
        results = suggest_products("گوشی")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["price"], 100_000)

    def test_correction(self):
        _product("لپ‌تاپ ایسوس")
        _product("لپ‌تاپ لنوو")
        from django.core.cache import cache

        cache.clear()  # واژگان کش‌شده پیشین
        # غلط تایپی: «لاپ تاپ» → «لپ تاپ» (با آستانه دوم)
        corrected = suggest_correction("لاپ تاپ")
        self.assertIn("لپ", corrected)

    def test_correction_keeps_valid(self):
        _product("گوشی سامسونگ")
        from django.core.cache import cache

        cache.clear()
        # عبارت درست تغییر نمی‌کند
        corrected = suggest_correction("گوشی سامسونگ")
        self.assertEqual(corrected, "گوشی سامسونگ")


class ImageSearchTests(TestCase):
    def test_identical_image_found(self):
        product = _product("کالای تصویری")
        product.images.create(image=_image_file(), alt="تصویر", phash="")  # هش در save محاسبه می‌شود
        uploaded = _image_file(color=(200, 30, 30))
        results = search_by_image(uploaded)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["product"].pk, product.pk)
        self.assertEqual(results[0]["distance"], 0)

    def test_different_image_not_found(self):
        product = _product("کالای تصویری متفاوت")
        # گرادیان عمودی در دیتابیس در برابر آپلود گرادیان افقی → ساختار کاملاً متفاوت
        product.images.create(image=_image_file(color=(10, 10, 200), vertical=True), alt="تصویر")
        uploaded = _image_file(color=(240, 240, 20), vertical=False)
        results = search_by_image(uploaded)
        self.assertEqual(len(results), 0)
