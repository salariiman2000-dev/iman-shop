"""مدل‌های جستجو: تاریخچه و مترادف‌ها."""
from django.conf import settings
from django.db import models

# کلید کش مترادف‌ها — بین مدل و سرویس مشترک است
SYNONYM_CACHE_KEY = "iman:search-synonyms"


class SearchQueryLog(models.Model):
    """تاریخچه جستجوها — هم برای بهبود نتایج و هم نمایش به کاربر."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="search_logs", verbose_name="کاربر",
    )
    session_key = models.CharField(max_length=40, blank=True, db_index=True)
    query = models.CharField("عبارت", max_length=200, db_index=True)
    results_count = models.PositiveIntegerField("تعداد نتایج", default=0)
    created_at = models.DateTimeField("زمان", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "جستجو"
        verbose_name_plural = "تاریخچه جستجو"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.query} ({self.results_count})"


class SearchSynonym(models.Model):
    """مترادف‌ها: عبارت ← معادل (در جستجو اعمال می‌شود)."""

    source = models.CharField("عبارت اصلی", max_length=100, unique=True)
    target = models.CharField("معادل", max_length=100,
                              help_text="این عبارت هم در جستجو لحاظ می‌شود.")

    class Meta:
        verbose_name = "مترادف"
        verbose_name_plural = "مترادف‌ها"

    def __str__(self):
        return f"{self.source} → {self.target}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        _clear_synonym_cache()

    def delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        _clear_synonym_cache()


def _clear_synonym_cache():
    from django.core.cache import cache

    cache.delete(SYNONYM_CACHE_KEY)
