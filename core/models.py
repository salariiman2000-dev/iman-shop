"""مدل‌های عمومی پروژه: تنظیمات سایت (Singleton)."""
from django.core.cache import cache
from django.db import models
from django.db.models.functions import Coalesce

SETTINGS_CACHE_KEY = "iman:site-setting"


class SiteSetting(models.Model):
    """تنظیمات فروشگاه — یک رکورد واحد (Singleton) که از پنل مدیریت قابل ویرایش است."""

    site_name = models.CharField("نام فروشگاه", max_length=100, default="ایمان")
    footer_text = models.TextField("متن فوتر", blank=True)
    contact_email = models.EmailField("ایمیل پشتیبانی", blank=True)
    contact_phone = models.CharField("تلفن پشتیبانی", max_length=20, blank=True)
    address = models.CharField("آدرس", max_length=300, blank=True)
    working_hours = models.CharField("ساعات کاری", max_length=200, blank=True)

    # مالی (تومان)
    tax_rate = models.PositiveSmallIntegerField("نرخ مالیات (٪)", default=10)
    shipping_cost = models.BigIntegerField("هزینه ارسال عادی", default=45_000)
    express_shipping_cost = models.BigIntegerField("هزینه ارسال فوری", default=90_000)
    free_shipping_threshold = models.BigIntegerField(
        "آستانه ارسال رایگان", default=5_000_000
    )

    # باشگاه مشتریان
    loyalty_points_per_toman = models.BigIntegerField(
        "هر چند تومان خرید یک امتیاز بدهد", default=50_000
    )
    loyalty_point_value = models.BigIntegerField("ارزش هر امتیاز (تومان)", default=1_000)
    loyalty_max_redeem_percent = models.PositiveSmallIntegerField(
        "حداکثر درصد استفاده امتیاز از مبلغ سفارش", default=20
    )

    # سئو
    default_meta_description = models.TextField(
        "توضیحات متا پیش‌فرض", blank=True,
        default="فروشگاه اینترنتی ایمان؛ خرید آنلاین با ارسال سریع، پرداخت امن و پشتیبانی حرفه‌ای.",
    )
    gsc_verification_code = models.CharField(
        "کد تأیید Google Search Console", max_length=200, blank=True,
        help_text="برای تحلیل رتبه صفحات، پس از اتصال سایت به Search Console اینجا کد را وارد کنید.",
    )

    instagram_url = models.URLField("اینستاگرام فروشگاه", blank=True)
    telegram_url = models.URLField("تلگرام فروشگاه", blank=True)

    updated_at = models.DateTimeField("آخرین بروزرسانی", auto_now=True)

    class Meta:
        verbose_name = "تنظیمات سایت"
        verbose_name_plural = "تنظیمات سایت"

    def __str__(self):
        return "تنظیمات فروشگاه"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(SETTINGS_CACHE_KEY)

    def delete(self, *args, **kwargs):  # pragma: no cover - تنظیمات حذف نمی‌شود
        pass

    @classmethod
    def get_settings(cls) -> "SiteSetting":
        """خواندن تنظیمات (با کش) — همیشه یک نمونه برمی‌گرداند."""
        obj = cache.get(SETTINGS_CACHE_KEY)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(SETTINGS_CACHE_KEY, obj, 600)
        return obj


class TimeStampedModel(models.Model):
    """مدل انتزاعی با تاریخ ساخت/بروزرسانی."""

    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("تاریخ بروزرسانی", auto_now=True)

    class Meta:
        abstract = True


def sum_or_zero(qs, field: str):
    """جمع امن یک فیلد (اگر هیچ رکوردی نبود صفر برگرداند)."""
    return qs.aggregate(total=Coalesce(models.Sum(field), 0))["total"]
