"""مدل‌های سئو: فیلدهای متا، ریدایرکت‌ها."""
from django.db import models


class SEOFields(models.Model):
    """فیلدهای سئوی قابل مدیریت برای هر مدل محتوایی (abstract)."""

    meta_title = models.CharField(
        "عنوان سئو", max_length=70, blank=True,
        help_text="در صورت خالی بودن، عنوان پیش‌فرض صفحه استفاده می‌شود.",
    )
    meta_description = models.TextField(
        "توضیحات متا", max_length=170, blank=True,
        help_text="توضیحی تا ۱۷۰ کاراکتر برای نمایش در نتایج جستجو.",
    )
    og_image = models.ImageField(
        "تصویر اوپن‌گراف", upload_to="seo/og/", blank=True, null=True,
        help_text="تصویری که هنگام اشتراک‌گذاری لینک در شبکه‌های اجتماعی نمایش داده می‌شود.",
    )
    noindex = models.BooleanField(
        "عدم ایندکس (noindex)", default=False,
        help_text="اگر فعال باشد، موتورهای جستجو از ایندکس کردن این صفحه منع می‌شوند.",
    )
    canonical_url = models.URLField("آدرس Canonical اختصاصی", blank=True)

    class Meta:
        abstract = True


class Redirect(models.Model):
    """مدیریت ریدایرکت‌ها برای حفظ سئو پس از تغییر آدرس‌ها."""

    old_path = models.CharField("آدرس قبلی", max_length=500, unique=True, db_index=True)
    new_path = models.CharField("آدرس جدید", max_length=500)
    status_code = models.PositiveSmallIntegerField(
        "کد وضعیت", choices=[(301, "دائمی (301)"), (302, "موقت (302)")], default=301,
    )
    is_active = models.BooleanField("فعال", default=True)
    hits = models.PositiveBigIntegerField("تعداد استفاده", default=0)
    created_at = models.DateTimeField("تاریخ ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("بروزرسانی", auto_now=True)

    class Meta:
        verbose_name = "ریدایرکت"
        verbose_name_plural = "ریدایرکت‌ها"
        ordering = ["old_path"]

    def __str__(self):
        return f"{self.old_path} ← {self.new_path}"

    @property
    def is_permanent(self) -> bool:
        return self.status_code == 301
