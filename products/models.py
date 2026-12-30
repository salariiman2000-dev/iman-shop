"""مدل‌های محصول: محصول، تنوع، ویژگی، تصویر، انبار."""
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.urls import reverse

from core.models import TimeStampedModel
from core.utils.images import dhash, make_thumbnail, process_upload
from core.utils.text import slugify_persian
from core.utils.validators import image_extension_validator, MaxImageSizeValidator
from seo.models import SEOFields


class Tag(models.Model):
    """برچسب‌های اختصاصی محصول."""

    name = models.CharField("نام برچسب", max_length=60, unique=True)
    slug = models.SlugField("اسلاگ", max_length=80, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = "برچسب"
        verbose_name_plural = "برچسب‌ها"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.name, "tag")
        super().save(*args, **kwargs)


class AttributeType(models.Model):
    """نوع ویژگی: رنگ، سایز، جنس، مدل و ... — برای مشخصات، فیلتر و تنوع."""

    title = models.CharField("عنوان", max_length=60)
    unit = models.CharField("واحد", max_length=20, blank=True)
    categories = models.ManyToManyField(
        "categories.Category", blank=True,
        related_name="attribute_types", verbose_name="دسته‌های مرتبط",
        help_text="خالی = در همه دسته‌ها قابل استفاده است.",
    )
    use_in_variants = models.BooleanField("قابل استفاده در تنوع", default=False)
    use_in_filters = models.BooleanField("نمایش در فیلترها", default=True)
    show_in_specs = models.BooleanField("نمایش در مشخصات", default=True)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "نوع ویژگی"
        verbose_name_plural = "انواع ویژگی"
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


class AttributeValue(models.Model):
    """مقدار ویژگی: قرمز، آبی، ۴۰، نخی و ..."""

    type = models.ForeignKey(
        AttributeType, on_delete=models.CASCADE,
        related_name="values", verbose_name="نوع ویژگی",
    )
    value = models.CharField("مقدار", max_length=120)
    color_hex = models.CharField(
        "کد رنگ", max_length=7, blank=True,
        help_text="برای ویژگی‌های رنگی؛ مانند #FF0000",
    )

    class Meta:
        verbose_name = "مقدار ویژگی"
        verbose_name_plural = "مقادیر ویژگی"
        unique_together = [("type", "value")]
        ordering = ["type__sort_order", "id"]

    def __str__(self):
        return f"{self.type.title}: {self.value}"


class ProductQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def in_stock(self):
        from django.db.models import Q

        return self.filter(Q(kind=Product.KIND_SIMPLE, stock__gt=0) | Q(kind=Product.KIND_VARIABLE, variants__stock__gt=0)).distinct()

    def with_related(self):
        """پیش‌بارگذاری برای جلوگیری از N+1."""
        return self.select_related("brand", "category").prefetch_related(
            "images", "tags", "attribute_values__attribute", "attribute_values__value"
        )

    def bestsellers(self):
        return self.active().filter(sales_count__gt=0).order_by("-sales_count")


class Product(SEOFields, TimeStampedModel):
    """محصول فروشگاه — ساده یا متغیر."""

    KIND_SIMPLE = "simple"
    KIND_VARIABLE = "variable"
    KIND_CHOICES = [
        (KIND_SIMPLE, "ساده"),
        (KIND_VARIABLE, "متغیر (دارای تنوع)"),
    ]

    name = models.CharField("نام محصول", max_length=220, db_index=True)
    slug = models.SlugField(
        "اسلاگ", max_length=250, unique=True, allow_unicode=True, db_index=True,
    )
    # متن نرمال‌شده برای جستجو (حروف عربی→فارسی، بدون نیم‌فاصله) — همگام با نام
    search_text = models.CharField(
        "متن جستجو (خودکار)", max_length=600, blank=True, db_index=True,
        editable=False,
    )
    category = models.ForeignKey(
        "categories.Category", on_delete=models.PROTECT,
        related_name="products", verbose_name="دسته‌بندی",
    )
    brand = models.ForeignKey(
        "brands.Brand", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="products", verbose_name="برند",
    )
    kind = models.CharField("نوع", max_length=10, choices=KIND_CHOICES, default=KIND_SIMPLE)
    short_description = models.CharField("توضیح کوتاه", max_length=300, blank=True)
    description = models.TextField("توضیحات کامل", blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="products", verbose_name="برچسب‌ها")

    price = models.BigIntegerField("قیمت (تومان)", default=0, db_index=True)
    discount_price = models.BigIntegerField(
        "قیمت با تخفیف (تومان)", null=True, blank=True,
    )
    cost_price = models.BigIntegerField(
        "بای تمام‌شده (تومان)", default=0,
        help_text="برای محاسبه سود در گزارش‌های مالی.",
    )
    stock = models.PositiveIntegerField("موجودی (محصول ساده)", default=0)

    is_active = models.BooleanField("فعال", default=True, db_index=True)
    rating_avg = models.DecimalField(
        "میانگین امتیاز", max_digits=3, decimal_places=2, default=Decimal("0"),
    )
    rating_count = models.PositiveIntegerField("تعداد نظرات", default=0)
    view_count = models.PositiveIntegerField("بازدید", default=0)
    sales_count = models.PositiveIntegerField("تعداد فروش", default=0)

    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["is_active", "price"]),
            models.Index(fields=["-sales_count"]),
            models.Index(fields=["-rating_avg"]),
        ]

    def __str__(self):
        return self.name

    # --- قیمت‌گذاری -------------------------------------------------------
    @property
    def effective_price(self) -> int:
        """قیمت نهایی محصول ساده یا کمترین قیمت تنوع محصول متغیر."""
        if self.kind == self.KIND_SIMPLE:
            return int(self.discount_price or self.price)
        return self._min_variant_price()

    def _min_variant_price(self) -> int:
        best = None
        for variant in self.variants.all():
            value = int(variant.discount_price or variant.price)
            if best is None or value < best:
                best = value
        return best or int(self.price)

    @property
    def discount_percent(self) -> int:
        if self.kind == self.KIND_VARIABLE:
            return 0
        if self.discount_price and self.price and self.price > self.discount_price:
            return round((self.price - self.discount_price) * 100 / self.price)
        return 0

    @property
    def in_stock(self) -> bool:
        if self.kind == self.KIND_SIMPLE:
            return self.stock > 0
        return any(v.stock > 0 for v in self.variants.all())

    @property
    def total_stock(self) -> int:
        if self.kind == self.KIND_SIMPLE:
            return self.stock
        return sum(v.stock for v in self.variants.all())

    @property
    def rating_distribution(self) -> list[dict]:
        """توزیع امتیازها (۵ تا ۱ ستاره) برای نمایش در صفحه محصول."""
        from django.db.models import Count

        from reviews.models import Review

        stats = dict(
            Review.objects.filter(product=self, status=Review.STATUS_APPROVED)
            .values_list("rating")
            .annotate(count=Count("id"))
        )
        total = sum(stats.values()) or 1
        return [
            {"stars": stars, "count": stats.get(stars, 0),
             "percent": round(stats.get(stars, 0) * 100 / total)}
            for stars in range(5, 0, -1)
        ]

    # --- نمایش ------------------------------------------------------------
    @property
    def primary_image(self):
        images = list(self.images.all())
        for image in images:
            if image.is_primary:
                return image
        return images[0] if images else None

    def get_absolute_url(self):
        return reverse("products:detail", args=[self.slug])

    def breadcrumbs(self):
        return [
            {"title": "فروشگاه", "url": reverse("products:shop")},
            {"title": self.category.name, "url": self.category.get_absolute_url()},
            {"title": self.name, "url": None},
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_persian(self.name, "product")
        # نگهداری متن نرمال‌شده برای جستجوی یکسان‌ساز (ك/ی عربی، نیم‌فاصله و ارقام)
        from core.utils.text import clean_search_text

        self.search_text = clean_search_text(f"{self.name} {self.short_description}")
        super().save(*args, **kwargs)

    def sync_min_price(self):
        """همگام‌سازی فیلد قیمت با کمترین قیمت تنوع (برای فیلتر و نمایش)."""
        if self.kind == self.KIND_VARIABLE:
            min_price = self._min_variant_price()
            if min_price and min_price != self.price:
                Product.objects.filter(pk=self.pk).update(price=min_price)
                self.price = min_price


class ProductImage(models.Model):
    """تصویر محصول با بندانگشتی و هش ادراکی (برای جستجوی تصویری)."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images", verbose_name="محصول",
    )
    image = models.ImageField(
        "تصویر", upload_to="products/%Y/%m/",
        validators=[image_extension_validator, MaxImageSizeValidator(max_mb=5)],
    )
    thumbnail = models.ImageField("بندانگشتی", upload_to="products/thumbs/%Y/%m/", blank=True)
    alt = models.CharField("متن جایگزین (alt)", max_length=180, blank=True)
    order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_primary = models.BooleanField("تصویر اصلی", default=False)
    phash = models.CharField("هش ادراکی", max_length=32, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "تصویر محصول"
        verbose_name_plural = "تصاویر محصولات"
        ordering = ["-is_primary", "order", "id"]

    def __str__(self):
        return f"تصویر {self.product}"

    def save(self, *args, **kwargs):
        if self.image and not self.phash:
            self._process_image()
        super().save(*args, **kwargs)
        if self.is_primary:
            self.product.images.exclude(pk=self.pk).update(is_primary=False)

    def _process_image(self):
        """تغییر اندازه، تولید بندانگشتی و هش ادراکی (یک‌بار برای هر تصویر)."""
        import io
        import os

        from django.core.files.base import ContentFile

        try:
            img = process_upload(self.image)
            base_name = os.path.splitext(os.path.basename(self.image.name))[0]

            buffer = io.BytesIO()
            img.save(buffer, format="WEBP", quality=85, optimize=True)
            self.image.save(
                f"{base_name}.webp", ContentFile(buffer.getvalue()), save=False
            )

            thumb_buffer = io.BytesIO()
            make_thumbnail(img, 480).save(thumb_buffer, format="WEBP", quality=80)
            self.thumbnail.save(
                f"{base_name}_thumb.webp",
                ContentFile(thumb_buffer.getvalue()), save=False,
            )
            self.phash = dhash(img)
        except Exception:
            # اعتبارسنجی فرم تصاویر خراب را رد می‌کند؛ در حالت عادی اینجا نمی‌رسیم
            pass


class ProductAttributeValue(models.Model):
    """مشخصات محصول (جفت نوع/مقدار) — مانند جنس: چرم."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE,
        related_name="attribute_values", verbose_name="محصول",
    )
    attribute = models.ForeignKey(
        AttributeType, on_delete=models.CASCADE,
        related_name="product_values", verbose_name="ویژگی",
    )
    value = models.ForeignKey(
        AttributeValue, on_delete=models.CASCADE,
        related_name="product_values", verbose_name="مقدار",
    )

    class Meta:
        verbose_name = "مشخصه محصول"
        verbose_name_plural = "مشخصات محصولات"
        unique_together = [("product", "attribute")]

    def __str__(self):
        return f"{self.product}: {self.attribute}={self.value}"


class ProductVariant(models.Model):
    """تنوع محصول (ترکیب ویژگی‌ها) با قیمت و موجودی مستقل."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="variants", verbose_name="محصول",
    )
    sku = models.CharField("کد تنوع (SKU)", max_length=60, unique=True, db_index=True)
    price = models.BigIntegerField("قیمت (تومان)", default=0)
    discount_price = models.BigIntegerField("قیمت با تخفیف", null=True, blank=True)
    stock = models.PositiveIntegerField("موجودی", default=0)
    is_default = models.BooleanField("تنوع پیش‌فرض", default=False)
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "تنوع محصول"
        verbose_name_plural = "تنوع‌های محصول"
        ordering = ["-is_default", "price"]

    def __str__(self):
        return f"{self.product} — {self.attributes_display}"

    @property
    def effective_price(self) -> int:
        return int(self.discount_price or self.price)

    @property
    def discount_percent(self) -> int:
        if self.discount_price and self.price and self.price > self.discount_price:
            return round((self.price - self.discount_price) * 100 / self.price)
        return 0

    @property
    def attributes_display(self) -> str:
        parts = [v.value.value for v in self.attribute_values.select_related("value")]
        return "، ".join(parts) if parts else "بدون تنوع"

    @property
    def attributes_data(self) -> list[dict]:
        """داده JSON برای انتخاب تنوع در صفحه محصول."""
        return [
            {"attribute": v.attribute.title, "value": v.value.value,
             "color_hex": v.value.color_hex}
            for v in self.attribute_values.select_related("attribute", "value")
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            self.product.variants.exclude(pk=self.pk).update(is_default=False)
        self.product.sync_min_price()

    def delete(self, *args, **kwargs):
        product = self.product
        super().delete(*args, **kwargs)
        product.sync_min_price()


class VariantAttributeValue(models.Model):
    """ویژگی‌های یک تنوع مشخص (رنگ/سایز و ...)."""

    variant = models.ForeignKey(
        ProductVariant, on_delete=models.CASCADE,
        related_name="attribute_values", verbose_name="تنوع",
    )
    attribute = models.ForeignKey(
        AttributeType, on_delete=models.CASCADE, verbose_name="ویژگی",
        limit_choices_to={"use_in_variants": True},
    )
    value = models.ForeignKey(
        AttributeValue, on_delete=models.CASCADE, verbose_name="مقدار",
    )

    class Meta:
        verbose_name = "ویژگی تنوع"
        verbose_name_plural = "ویژگی‌های تنوع"
        unique_together = [("variant", "attribute")]

    def __str__(self):
        return f"{self.variant}: {self.attribute}={self.value}"


class ProductRelation(models.Model):
    """روابط محصول: مرتبط، مکمل، مشابه."""

    KIND_RELATED = "related"
    KIND_COMPLEMENTARY = "complementary"
    KIND_SIMILAR = "similar"
    KIND_CHOICES = [
        (KIND_RELATED, "مرتبط"),
        (KIND_COMPLEMENTARY, "مکمل"),
        (KIND_SIMILAR, "مشابه"),
    ]

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="relations_from", verbose_name="محصول",
    )
    related = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="relations_to", verbose_name="محصول مقصد",
    )
    kind = models.CharField("نوع رابطه", max_length=15, choices=KIND_CHOICES, db_index=True)

    class Meta:
        verbose_name = "رابطه محصول"
        verbose_name_plural = "روابط محصولات"
        unique_together = [("product", "related", "kind")]

    def __str__(self):
        kind = self.get_kind_display()
        return f"{self.product} ({kind}) → {self.related}"


class StockChange(models.Model):
    """ثبت تغییرات موجودی انبار برای امکان حسابداری و پیگیری."""

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="stock_changes", verbose_name="محصول",
    )
    variant = models.ForeignKey(
        ProductVariant, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="stock_changes", verbose_name="تنوع",
    )
    delta = models.IntegerField("مقدار تغییر (+/-)")
    reason = models.CharField("علت", max_length=20, choices=[
        ("order", "فروش سفارش"), ("restock", "شارژ انبار"), ("cancel", "لغو سفارش"),
        ("adjust", "اصلاح دستی"), ("return", "مرجوعی"),
    ])
    note = models.CharField("توضیح", max_length=250, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="stock_changes", verbose_name="کاربر",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "تغییر انبار"
        verbose_name_plural = "تغییرات انبار"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product}: {self.delta:+d} ({self.get_reason_display()})"

    @classmethod
    def log(cls, *, product, delta, reason, variant=None, note="", user=None):
        return cls.objects.create(
            product=product, variant=variant, delta=delta,
            reason=reason, note=note, created_by=user,
        )
