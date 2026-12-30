"""دسته‌بندی چندسطحی نامحدود."""
from django.db import models
from django.urls import reverse

from core.utils.text import slugify_persian
from seo.models import SEOFields


class CategoryManager(models.Manager):
    def active(self):
        return self.get_queryset().filter(is_active=True)


class Category(SEOFields, models.Model):
    """دسته‌بندی با ساختار درختی (والد/فرزند به هر عمق)."""

    name = models.CharField("نام", max_length=120)
    slug = models.SlugField("اسلاگ", max_length=150, unique=True, allow_unicode=True, db_index=True)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE,
        related_name="children", verbose_name="دسته والد",
    )
    description = models.TextField("توضیحات", blank=True)
    image = models.ImageField("تصویر", upload_to="categories/", blank=True, null=True)
    is_active = models.BooleanField("فعال", default=True)
    sort_order = models.PositiveIntegerField("ترتیب", default=0)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("بروزرسانی", auto_now=True)

    objects = CategoryManager()

    class Meta:
        verbose_name = "دسته‌بندی"
        verbose_name_plural = "دسته‌بندی‌ها"
        ordering = ["sort_order", "name"]
        indexes = [
            models.Index(fields=["is_active", "parent"]),
            models.Index(fields=["sort_order"]),
        ]

    def __str__(self):
        return self.full_path

    @property
    def full_path(self) -> str:
        parents = [c.name for c in self.ancestors]
        return " ← ".join([*parents, self.name])

    @property
    def ancestors(self) -> list["Category"]:
        """زنجیره والد‌ها از ریشه تا والد مستقیم."""
        chain, node = [], self.parent
        while node:
            chain.insert(0, node)
            node = node.parent
        return chain

    def get_descendants(self, include_self: bool = True) -> list[int]:
        """شناسه‌های همه فرزندان (برای فیلتر محصولات زیرشاخه)."""
        ids = [self.pk] if include_self else []
        for child in self.children.all():
            ids.extend(child.get_descendants(include_self=True))
        return ids

    def get_absolute_url(self):
        return reverse("categories:detail", args=[self.slug])

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.name, "category")
        super().save(*args, **kwargs)
