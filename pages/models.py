"""صفحه‌ساز: صفحات، بخش‌ها، بنرها و لینک‌های منو."""
from django.db import models
from django.urls import reverse
from django.utils import timezone

from core.utils.text import slugify_persian
from core.utils.validators import image_extension_validator
from seo.models import SEOFields


class PageQuerySet(models.QuerySet):
    def published(self):
        """صفحات منتشرشده؛ صفحات زمان‌بندی‌شده پس از موعد، منتشر تلقی می‌شوند."""
        now = timezone.now()
        return self.filter(
            models.Q(status=Page.STATUS_PUBLISHED)
            | models.Q(status=Page.STATUS_SCHEDULED, published_at__lte=now)
        )


class Page(SEOFields, models.Model):
    """صفحه قابل ساخت — شامل صفحه اصلی (slug=home) و صفحات فرود."""

    STATUS_DRAFT = "draft"
    STATUS_SCHEDULED = "scheduled"
    STATUS_PUBLISHED = "published"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "پیش‌نویس"),
        (STATUS_SCHEDULED, "زمان‌بندی‌شده"),
        (STATUS_PUBLISHED, "منتشرشده"),
    ]

    title = models.CharField("عنوان صفحه", max_length=150)
    slug = models.SlugField(
        "اسلاگ", max_length=180, unique=True, allow_unicode=True, db_index=True,
        help_text="برای صفحه اصلی از home استفاده کنید.",
    )
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES,
                              default=STATUS_DRAFT, db_index=True)
    published_at = models.DateTimeField(
        "تاریخ انتشار", null=True, blank=True,
        help_text="برای زمان‌بندی انتشار؛ خالی = با انتشار دستی",
    )
    is_landing = models.BooleanField("صفحه فرود (Landing)", default=False)
    show_in_footer = models.BooleanField("نمایش در فوتر", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = PageQuerySet.as_manager()

    class Meta:
        verbose_name = "صفحه"
        verbose_name_plural = "صفحات"
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        if self.slug == "home":
            return reverse("pages:home")
        return reverse("pages:page", args=[self.slug])

    @property
    def is_published(self) -> bool:
        if self.status == self.STATUS_PUBLISHED:
            return True
        return self.status == self.STATUS_SCHEDULED and (
            self.published_at and self.published_at <= timezone.now()
        )

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.title, "page")
        super().save(*args, **kwargs)


class PageSection(models.Model):
    """بخش‌های صفحه — هر بخش با نوع و پیکربندی خودش رندر می‌شود."""

    TYPE_HERO = "hero"
    TYPE_RICH_TEXT = "rich_text"
    TYPE_PRODUCTS = "products"
    TYPE_BANNER = "banner"
    TYPE_CATEGORIES = "categories"
    TYPE_CTA = "cta"
    TYPE_FEATURES = "features"
    TYPE_CHOICES = [
        (TYPE_HERO, "بنر اصلی (Hero)"),
        (TYPE_RICH_TEXT, "متن و محتوا"),
        (TYPE_PRODUCTS, "نمایش محصولات"),
        (TYPE_BANNER, "بنر تصویری"),
        (TYPE_CATEGORIES, "نمایش دسته‌بندی‌ها"),
        (TYPE_CTA, "دعوت به اقدام (CTA)"),
        (TYPE_FEATURES, "ویژگی‌های فروشگاه"),
    ]

    SOURCE_CHOICES = [
        ("manual", "انتخاب دستی محصولات"),
        ("bestsellers", "پرفروش‌ترین‌ها"),
        ("newest", "جدیدترین‌ها"),
        ("discounted", "تخفیف‌دارها"),
        ("category", "از یک دسته‌بندی"),
    ]

    page = models.ForeignKey(
        Page, on_delete=models.CASCADE, related_name="sections", verbose_name="صفحه",
    )
    section_type = models.CharField("نوع بخش", max_length=20, choices=TYPE_CHOICES)
    title = models.CharField("عنوان بخش", max_length=150, blank=True)
    subtitle = models.CharField("زیرعنوان", max_length=250, blank=True)
    content = models.TextField("محتوا (متن/HTML امن)", blank=True)
    image = models.ImageField("تصویر", upload_to="pages/%Y/%m/", blank=True, null=True,
                              validators=[image_extension_validator])
    button_text = models.CharField("متن دکمه", max_length=60, blank=True)
    button_url = models.CharField("لینک دکمه", max_length=300, blank=True)
    link_url = models.CharField("لینک بنر", max_length=300, blank=True)
    product_source = models.CharField(
        "منبع محصولات", max_length=15, choices=SOURCE_CHOICES, blank=True,
    )
    category = models.ForeignKey(
        "categories.Category", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="page_sections", verbose_name="دسته (برای منبع category)",
    )
    products = models.ManyToManyField(
        "products.Product", blank=True, related_name="page_sections",
        verbose_name="محصولات (انتخاب دستی)",
    )
    product_count = models.PositiveSmallIntegerField("تعداد نمایش", default=8)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "بخش صفحه"
        verbose_name_plural = "بخش‌های صفحات"
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.page} — {self.get_section_type_display()}"

    def get_products(self):
        """محصولات بخش بر اساس منبع."""
        from products.models import Product

        if not self.is_active:
            return Product.objects.none()
        if self.product_source == "manual":
            return self.products.filter(is_active=True)[: self.product_count]
        if self.product_source == "bestsellers":
            return Product.objects.active().order_by("-sales_count")[: self.product_count]
        if self.product_source == "newest":
            return Product.objects.active().order_by("-created_at")[: self.product_count]
        if self.product_source == "discounted":
            return (
                Product.objects.active()
                .filter(discount_price__isnull=False)
                .order_by("-sales_count")
                [: self.product_count]
            )
        if self.product_source == "category" and self.category:
            ids = self.category.get_descendants(include_self=True)
            return Product.objects.active().filter(category_id__in=ids)[: self.product_count]
        return Product.objects.none()


class Banner(models.Model):
    """بنرهای تبلیغاتی — در موقعیت‌های مختلف نمایش داده می‌شوند."""

    POSITION_HOME = "home"
    POSITION_SHOP = "shop"
    POSITION_BLOG = "blog"
    POSITION_ALL = "all"
    POSITION_CHOICES = [
        (POSITION_HOME, "صفحه اصلی"),
        (POSITION_SHOP, "صفحه فروشگاه"),
        (POSITION_BLOG, "وبلاگ"),
        (POSITION_ALL, "همه‌جا"),
    ]

    title = models.CharField("عنوان", max_length=120)
    image = models.ImageField("تصویر", upload_to="banners/%Y/%m/",
                             validators=[image_extension_validator])
    url = models.URLField("لینک", blank=True)
    alt = models.CharField("متن جایگزین", max_length=180, blank=True)
    position = models.CharField("موقعیت", max_length=10, choices=POSITION_CHOICES,
                               default=POSITION_HOME, db_index=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)
    starts_at = models.DateTimeField("شروع نمایش", null=True, blank=True)
    ends_at = models.DateTimeField("پایان نمایش", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "بنر"
        verbose_name_plural = "بنرها"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    @property
    def is_visible(self) -> bool:
        now = timezone.now()
        if not self.is_active:
            return False
        if self.starts_at and now < self.starts_at:
            return False
        if self.ends_at and now > self.ends_at:
            return False
        return True


class NavigationLink(models.Model):
    """لینک‌های فوتر — مدیریت لینک‌های داخلی/خارجی."""

    title = models.CharField("عنوان", max_length=100)
    url = models.CharField("آدرس", max_length=300)
    location = models.CharField("محل", max_length=20, default="footer", db_index=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)

    class Meta:
        verbose_name = "لینک منو"
        verbose_name_plural = "لینک‌های منو"
        ordering = ["location", "order"]

    def __str__(self):
        return self.title
