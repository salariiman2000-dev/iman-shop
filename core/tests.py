"""تست‌های هسته: تقویم شمسی، متن فارسی، صفحه‌بندی و تنظیمات."""
from datetime import datetime

from django.test import TestCase

from core.models import SiteSetting
from core.utils.jalali import format_jalali, gregorian_to_jalali, jalali_to_gregorian
from core.utils.pagination import QueryStringBuilder
from core.utils.text import (
    clean_search_text,
    format_price,
    normalize_persian,
    slugify_persian,
    to_english_digits,
    to_persian_digits,
)


class JalaliTests(TestCase):
    def test_known_dates(self):
        """تاریخ‌های شناخته‌شده (اعتبارسنجی‌شده با کتابخانه مرجع جلالی)."""
        self.assertEqual(gregorian_to_jalali(2026, 3, 21), (1405, 1, 1))
        self.assertEqual(gregorian_to_jalali(2026, 12, 29), (1405, 10, 8))
        self.assertEqual(gregorian_to_jalali(2027, 3, 21), (1406, 1, 1))
        self.assertEqual(gregorian_to_jalali(2025, 3, 20), (1403, 12, 30))

    def test_round_trip(self):
        """رفت‌وبرگشت کامل در یک بازه ۴ ساله."""
        from datetime import date, timedelta

        day = date(2024, 1, 1)
        while day < date(2028, 1, 1):
            jy, jm, jd = gregorian_to_jalali(day.year, day.month, day.day)
            self.assertEqual(jalali_to_gregorian(jy, jm, jd),
                             (day.year, day.month, day.day), f"خطا در {day}")
            day += timedelta(days=11)  # نمونه‌گیری هر ۱۱ روز

    def test_month_names(self):
        self.assertIn("فروردین", format_jalali(datetime(2026, 3, 21)))

    def test_leap_year_esfand(self):
        # سال کبیسی ۱۴۰۳ → اسفند ۳۰ روز؛ ۱۴۰۳/۱۲/۳۰ = ۲۰۲۵/۳/۲۰
        self.assertEqual(jalali_to_gregorian(1403, 12, 30), (2025, 3, 20))
        # سال عادی ۱۴۰۴ → اسفند ۲۹ روز؛ ۱۴۰۴/۱۲/۲۹ = ۲۰۲۶/۳/۲۰
        self.assertEqual(jalali_to_gregorian(1404, 12, 29), (2026, 3, 20))


class PersianTextTests(TestCase):
    def test_english_digits(self):
        self.assertEqual(to_english_digits("۱۲۳۴۵"), "12345")
        self.assertEqual(to_english_digits("٤٥٦"), "456")  # ارقام عربی

    def test_persian_digits(self):
        self.assertEqual(to_persian_digits(12345), "۱۲۳۴۵")

    def test_normalize_arabic_chars(self):
        self.assertEqual(normalize_persian("كيك يزيد"), "کیک یزید")

    def test_clean_search_text(self):
        # نیم‌فاصله → فاصله، حروف عربی → فارسی، حروف کوچک
        self.assertEqual(clean_search_text("کفش‌ورزشي"), "کفش ورزشی")
        self.assertEqual(clean_search_text("  LAPTOP  "), "laptop")

    def test_format_price(self):
        # جداکننده هزارگان: فاصله باریک
        self.assertEqual(format_price(1250000), "1\u2009250\u2009000")
        self.assertEqual(format_price("bad"), "bad")

    def test_slugify(self):
        self.assertEqual(slugify_persian("کفش ورزشی نایک"), "کفش-ورزشی-نایک")
        self.assertEqual(slugify_persian("!!!"), "item")


class SiteSettingTests(TestCase):
    def test_singleton(self):
        setting = SiteSetting.get_settings()
        setting_again = SiteSetting.get_settings()
        self.assertEqual(setting.pk, setting_again.pk)
        self.assertEqual(setting.pk, 1)


class PaginationHelperTests(TestCase):
    def test_page_url_preserves_filters(self):
        from django.test import RequestFactory

        request = RequestFactory().get("/shop/?sort=cheapest&in_stock=1")
        builder = QueryStringBuilder(request)
        self.assertIn("sort=cheapest", builder.page_url(2))
        self.assertIn("in_stock=1", builder.page_url(2))
        self.assertIn("page=2", builder.page_url(2))
