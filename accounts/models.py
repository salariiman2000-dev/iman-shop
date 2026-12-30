"""مدل‌های حساب کاربری: کاربر، توکن ایمیل، آدرس، نشست‌ها، علاقه‌مندی‌ها."""
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone

from core.utils.validators import image_extension_validator, iran_phone_validator


class UserManager(BaseUserManager):
    """مدیریت کاربران با ایمیل به‌عنوان شناسه ورود."""

    use_in_migrations = True

    def _create(self, email, password, **extra):
        if not email:
            raise ValueError("ایمیل الزامی است.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("email_verified", True)
        if not extra.get("is_staff") or not extra.get("is_superuser"):
            raise ValueError("کاربر مدیر باید staff و superuser باشد.")
        return self._create(email, password, **extra)


class User(AbstractUser):
    """کاربر فروشگاه ایمان — ورود فقط با ایمیل."""

    username = None
    email = models.EmailField("ایمیل", unique=True, db_index=True)
    phone = models.CharField(
        "موبایل", max_length=15, blank=True, validators=[iran_phone_validator],
        help_text="صرفاً برای هماهنگی ارسال سفارش؛ هیچ پیامکی ارسال نمی‌شود.",
    )
    email_verified = models.BooleanField("ایمیل تأییدشده", default=False)
    avatar = models.ImageField(
        "تصویر پروفایل", upload_to="avatars/", blank=True, null=True,
        validators=[image_extension_validator],
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"

    def __str__(self):
        return self.email

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip() or self.email


class EmailToken(models.Model):
    """توکن‌های یک‌بارمصرف: تأیید ایمیل و بازیابی رمز عبور."""

    KIND_VERIFY = "verify"
    KIND_RESET = "reset"
    KIND_CHOICES = [(KIND_VERIFY, "تأیید ایمیل"), (KIND_RESET, "بازیابی رمز عبور")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="email_tokens", verbose_name="کاربر",
    )
    kind = models.CharField("نوع", max_length=10, choices=KIND_CHOICES, db_index=True)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    expires_at = models.DateTimeField("انقضا", db_index=True)
    used_at = models.DateTimeField("زمان استفاده", null=True, blank=True)
    created_at = models.DateTimeField("ایجاد", auto_now_add=True)

    class Meta:
        verbose_name = "توکن ایمیل"
        verbose_name_plural = "توکن‌های ایمیل"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} / {self.get_kind_display()}"

    @property
    def is_usable(self) -> bool:
        return self.used_at is None and self.expires_at > timezone.now()

    @classmethod
    def issue(cls, user, kind: str, minutes: int = 60 * 24) -> "EmailToken":
        """صدور توکن جدید؛ توکن‌های قبلی همان نوع باطل می‌شوند."""
        cls.objects.filter(user=user, kind=kind, used_at__isnull=True).update(used_at=timezone.now())
        return cls.objects.create(
            user=user, kind=kind,
            expires_at=timezone.now() + timezone.timedelta(minutes=minutes),
        )

    @classmethod
    def consume(cls, token_str: str, kind: str):
        """بازیابی توکن معتبر و مصرف آن؛ None اگر نامعتبر بود."""
        try:
            obj = cls.objects.select_related("user").get(token=token_str, kind=kind)
        except (cls.DoesNotExist, ValueError, TypeError):
            return None
        if not obj.is_usable:
            return None
        obj.used_at = timezone.now()
        obj.save(update_fields=["used_at"])
        return obj


class Address(models.Model):
    """آدرس ارسال سفارش (چند آدرس برای هر کاربر)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="addresses", verbose_name="کاربر",
    )
    title = models.CharField("عنوان آدرس", max_length=50, default="خانه")
    receiver_name = models.CharField("نام گیرنده", max_length=100)
    phone = models.CharField("موبایل گیرنده", max_length=15, validators=[iran_phone_validator])
    province = models.CharField("استان", max_length=50)
    city = models.CharField("شهر", max_length=50)
    postal_code = models.CharField("کد پستی", max_length=10, db_index=True)
    line = models.TextField("نشانی کامل")
    is_default = models.BooleanField("آدرس پیش‌فرض", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "آدرس"
        verbose_name_plural = "آدرس‌ها"
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        return f"{self.title} — {self.city}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            self.user.addresses.exclude(pk=self.pk).update(is_default=False)


class UserSession(models.Model):
    """نشست‌های فعال کاربر برای مدیریت دستگاه‌ها."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="sessions", verbose_name="کاربر",
    )
    session_key = models.CharField(max_length=40, unique=True, db_index=True)
    user_agent = models.CharField("مرورگر/دستگاه", max_length=300, blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField("ورود", auto_now_add=True)
    last_activity = models.DateTimeField("آخرین فعالیت", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "نشست کاربر"
        verbose_name_plural = "نشست‌های کاربر"
        ordering = ["-last_activity"]

    def __str__(self):
        return f"{self.user} @ {self.ip_address or 'نامشخص'}"

    @property
    def device_name(self) -> str:
        ua = self.user_agent.lower()
        if "mobile" in ua or "android" in ua or "iphone" in ua:
            if "iphone" in ua or "ipad" in ua:
                return "iOS"
            return "اندروید"
        if "windows" in ua:
            return "ویندوز"
        if "mac" in ua:
            return "مک"
        if "linux" in ua:
            return "لینوکس"
        return "دستگاه ناشناس"


class WishlistItem(models.Model):
    """لیست علاقه‌مندی‌ها."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="wishlist", verbose_name="کاربر",
    )
    product = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE,
        related_name="wishlisted_by", verbose_name="محصول",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "علاقه‌مندی"
        verbose_name_plural = "لیست علاقه‌مندی‌ها"
        unique_together = [("user", "product")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} ← {self.product}"


class RecentlyViewed(models.Model):
    """محصولات اخیراً بازدیدشده."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="recently_viewed", verbose_name="کاربر",
    )
    product = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE,
        related_name="viewed_by", verbose_name="محصول",
    )
    viewed_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "بازدید اخیر"
        verbose_name_plural = "بازدیدهای اخیر"
        unique_together = [("user", "product")]
        ordering = ["-viewed_at"]

    def __str__(self):
        return f"{self.user} ← {self.product}"

    @classmethod
    def record(cls, user, product) -> None:
        """ثبت بازدید محصول توسط کاربر."""
        cls.objects.update_or_create(user=user, product=product, defaults={"viewed_at": timezone.now()})


class AccountDeletionRequest(models.Model):
    """درخواست حذف اطلاعات حساب."""

    STATUS_PENDING = "pending"
    STATUS_PROCESSED = "processed"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار بررسی"),
        (STATUS_PROCESSED, "انجام شد"),
        (STATUS_REJECTED, "رد شد"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="deletion_request", verbose_name="کاربر",
    )
    reason = models.TextField("دلیل درخواست", blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    requested_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "درخواست حذف حساب"
        verbose_name_plural = "درخواست‌های حذف حساب"

    def __str__(self):
        return f"درخواست حذف {self.user}"
