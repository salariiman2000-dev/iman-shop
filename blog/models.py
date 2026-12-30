"""وبلاگ: مقالات، دسته‌بندی، برچسب و پیوند داخلی به محصولات."""
from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.utils.text import slugify_persian
from core.utils.validators import image_extension_validator
from seo.models import SEOFields


class BlogCategory(models.Model):
    """دسته‌بندی مقالات."""

    name = models.CharField("نام", max_length=100, unique=True)
    slug = models.SlugField("اسلاگ", max_length=130, unique=True, allow_unicode=True)
    description = models.TextField("توضیح", blank=True)

    class Meta:
        verbose_name = "دسته مقاله"
        verbose_name_plural = "دسته‌های مقالات"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("blog:category", args=[self.slug])

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.name, "blog-cat")
        super().save(*args, **kwargs)


class BlogTag(models.Model):
    """برچسب مقالات."""

    name = models.CharField("نام برچسب", max_length=60, unique=True)
    slug = models.SlugField("اسلاگ", max_length=80, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = "برچسب مقاله"
        verbose_name_plural = "برچسب‌های مقالات"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.name, "blog-tag")
        super().save(*args, **kwargs)


class PostQuerySet(models.QuerySet):
    def published(self):
        now = timezone.now()
        return self.filter(
            status=Post.STATUS_PUBLISHED, published_at__isnull=False,
            published_at__lte=now,
        )


class Post(SEOFields, models.Model):
    """مقاله وبلاگ."""

    STATUS_DRAFT = "draft"
    STATUS_SCHEDULED = "scheduled"
    STATUS_PUBLISHED = "published"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "پیش‌نویس"),
        (STATUS_SCHEDULED, "زمان‌بندی‌شده"),
        (STATUS_PUBLISHED, "منتشرشده"),
    ]

    title = models.CharField("عنوان", max_length=200)
    slug = models.SlugField("اسلاگ", max_length=230, unique=True, allow_unicode=True, db_index=True)
    category = models.ForeignKey(
        BlogCategory, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="posts", verbose_name="دسته",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="blog_posts", verbose_name="نویسنده",
        limit_choices_to={"is_staff": True},
    )
    featured_image = models.ImageField(
        "تصویر شاخص", upload_to="blog/%Y/%m/", blank=True, null=True,
        validators=[image_extension_validator],
    )
    excerpt = models.CharField("خلاصه", max_length=300, blank=True)
    body = models.TextField("محتوا")
    tags = models.ManyToManyField(BlogTag, blank=True, related_name="posts", verbose_name="برچسب‌ها")
    # پیوند داخلی: محصولات مرتبط با مقاله (لینک‌سازی داخلی سئو)
    related_products = models.ManyToManyField(
        "products.Product", blank=True, related_name="blog_posts", verbose_name="محصولات مرتبط",
    )
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES,
                              default=STATUS_DRAFT, db_index=True)
    published_at = models.DateTimeField("تاریخ انتشار", null=True, blank=True, db_index=True)
    view_count = models.PositiveIntegerField("بازدید", default=0)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("بروزرسانی", auto_now=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = "مقاله"
        verbose_name_plural = "مقالات"
        ordering = ["-published_at", "-created_at"]
        indexes = [models.Index(fields=["status", "published_at"])]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:detail", args=[self.slug])

    def publish_if_due(self) -> bool:
        """انتشار خودکار مقالات زمان‌بندی‌شده که زمانشان رسیده است."""
        if self.status == self.STATUS_SCHEDULED and self.published_at:
            if timezone.now() >= self.published_at:
                self.status = self.STATUS_PUBLISHED
                self.save(update_fields=["status", "updated_at"])
                return True
        return False

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.title, "post")
        if not self.excerpt:
            self.excerpt = self.body[:280]
        super().save(*args, **kwargs)
