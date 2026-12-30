"""برندها و تولیدکنندگان."""
from django.db import models
from django.urls import reverse

from core.utils.text import slugify_persian
from seo.models import SEOFields


class Brand(SEOFields, models.Model):
    name = models.CharField("نام برند", max_length=100, unique=True)
    slug = models.SlugField("اسلاگ", max_length=130, unique=True, allow_unicode=True, db_index=True)
    logo = models.ImageField("لوگو", upload_to="brands/", blank=True, null=True)
    description = models.TextField("توضیحات", blank=True)
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("بروزرسانی", auto_now=True)

    class Meta:
        verbose_name = "برند"
        verbose_name_plural = "برندها"
        ordering = ["name"]
        indexes = [models.Index(fields=["is_active"])]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("brands:detail", args=[self.slug])

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.name, "brand")
        super().save(*args, **kwargs)
