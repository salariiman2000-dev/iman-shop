"""نظام نظرات: امتیازدهی، نظر با تصویر/ویدئو، پاسخ فروشگاه، پرسش و پاسخ."""
from django.conf import settings
from django.db import models


class Review(models.Model):
    """نظر و امتیاز کاربر به محصول."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار تأیید"),
        (STATUS_APPROVED, "تأییدشده"),
        (STATUS_REJECTED, "ردشده"),
    ]

    product = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE,
        related_name="reviews", verbose_name="محصول",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="reviews", verbose_name="کاربر",
    )
    order_item = models.ForeignKey(
        "orders.OrderItem", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="reviews", verbose_name="قلم سفارش (خرید واقعی)",
    )
    rating = models.PositiveSmallIntegerField("امتیاز", choices=[(i, str(i)) for i in range(1, 6)])
    title = models.CharField("عنوان نظر", max_length=120, blank=True)
    body = models.TextField("متن نظر")
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    is_verified_buyer = models.BooleanField("خریدار تأییدشده", default=False)
    helpful_count = models.PositiveIntegerField("رأی مفید", default=0)
    report_count = models.PositiveIntegerField("تعداد گزارش", default=0)
    reply = models.TextField("پاسخ فروشگاه", blank=True)
    replied_at = models.DateTimeField("زمان پاسخ", null=True, blank=True)
    created_at = models.DateTimeField("تاریخ ثبت", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("بروزرسانی", auto_now=True)

    class Meta:
        verbose_name = "نظر"
        verbose_name_plural = "نظرات"
        unique_together = [("user", "product")]
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["product", "status"])]

    def __str__(self):
        return f"{self.product} — {self.rating} ستاره ({self.user})"

    @property
    def short_body(self) -> str:
        return self.body if len(self.body) <= 160 else f"{self.body[:157]}..."

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # همگام‌سازی خودکار میانگین امتیاز محصول
        self.update_product_rating()

    def update_product_rating(self):
        """به‌روزرسانی میانگین امتیاز محصول پس از تغییر/تأیید نظر."""
        from django.db.models import Avg, Count

        from products.models import Product

        stats = Review.objects.filter(product=self.product, status=self.STATUS_APPROVED).aggregate(
            avg=Avg("rating"), total=Count("id")
        )
        Product.objects.filter(pk=self.product_id).update(
            rating_avg=round(stats["avg"] or 0, 2),
            rating_count=stats["total"] or 0,
        )


class ReviewAttachment(models.Model):
    """پیوست نظر: تصویر یا ویدئو."""

    KIND_IMAGE = "image"
    KIND_VIDEO = "video"
    KIND_CHOICES = [(KIND_IMAGE, "تصویر"), (KIND_VIDEO, "ویدئو")]

    review = models.ForeignKey(
        Review, on_delete=models.CASCADE, related_name="attachments", verbose_name="نظر",
    )
    file = models.FileField("فایل", upload_to="reviews/%Y/%m/")
    kind = models.CharField("نوع", max_length=5, choices=KIND_CHOICES, default=KIND_IMAGE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "پیوست نظر"
        verbose_name_plural = "پیوست‌های نظرات"

    def __str__(self):
        return f"{self.get_kind_display()} برای {self.review}"


class ReviewHelpfulVote(models.Model):
    """رأی «مفید بود» به نظر."""

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="helpful_votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="helpful_votes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "رأی مفید"
        verbose_name_plural = "رأی‌های مفید"
        unique_together = [("review", "user")]

    def __str__(self):
        return f"{self.user} ← {self.review}"


class ReviewReport(models.Model):
    """گزارش نظر نامناسب."""

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="reports")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="review_reports",
    )
    reason = models.CharField("دلیل", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "گزارش نظر"
        verbose_name_plural = "گزارش‌های نظرات"
        unique_together = [("review", "user")]

    def __str__(self):
        return f"گزارش {self.user} ← {self.review}"


class Question(models.Model):
    """پرسش کاربر درباره محصول."""

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_APPROVED, "تأییدشده"),
        (STATUS_REJECTED, "ردشده"),
    ]

    product = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE,
        related_name="questions", verbose_name="محصول",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="questions", verbose_name="پرسشگر",
    )
    body = models.TextField("متن پرسش", max_length=600)
    status = models.CharField("وضعیت", max_length=10, choices=STATUS_CHOICES, default=STATUS_APPROVED, db_index=True)
    created_at = models.DateTimeField("تاریخ", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "پرسش"
        verbose_name_plural = "پرسش‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"پرسش {self.user} درباره {self.product}"


class Answer(models.Model):
    """پاسخ به پرسش (کاربر یا فروشگاه)."""

    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="answers", verbose_name="پرسش",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="answers", verbose_name="پاسخگو",
    )
    body = models.TextField("متن پاسخ", max_length=1000)
    is_official = models.BooleanField("پاسخ رسمی فروشگاه", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "پاسخ"
        verbose_name_plural = "پاسخ‌ها"
        ordering = ["-is_official", "created_at"]

    def __str__(self):
        return f"پاسخ {self.user} به {self.question}"
