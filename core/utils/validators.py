"""اعتبارسنج‌های اختصاصی پروژه."""
import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils.deconstruct import deconstructible

from core.utils.text import to_english_digits

IR_PHONE_RE = r"^09\d{9}$"
IR_POSTAL_RE = r"^\d{10}$"


def iran_phone_validator(value: str) -> None:
    """اعتبارسنجی شماره موبایل ایران."""
    RegexValidator(
        regex=IR_PHONE_RE,
        message="شماره موبایل معتبر نیست. نمونه صحیح: 09123456789",
    )(to_english_digits(str(value)))


def iran_postal_validator(value: str) -> None:
    """اعتبارسنجی کد پستی ۱۰ رقمی."""
    RegexValidator(
        regex=IR_POSTAL_RE,
        message="کد پستی باید دقیقاً ۱۰ رقم باشد.",
    )(to_english_digits(str(value)))


def image_extension_validator(file) -> None:
    """فقط پسوندهای تصویری مجاز."""
    ext = os.path.splitext(file.name or "")[1].lstrip(".").lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("فقط تصاویر با فرمت JPG، PNG یا WEBP پذیرفته می‌شود.")


def video_extension_validator(file) -> None:
    """فقط پسوندهای ویدئویی مجاز."""
    ext = os.path.splitext(file.name or "")[1].lstrip(".").lower()
    if ext not in settings.ALLOWED_VIDEO_EXTENSIONS:
        raise ValidationError("فقط ویدئوهای MP4 یا WebM پذیرفته می‌شود.")


def file_size_validator(file, max_mb: int) -> None:
    """محدودیت حجم فایل آپلودی."""
    if file.size and file.size > max_mb * 1024 * 1024:
        raise ValidationError(f"حجم فایل نباید از {max_mb} مگابایت بیشتر باشد.")


@deconstructible
class MaxImageSizeValidator:
    """اعتبارسنج حجم تصویر (مگابایت)."""

    def __init__(self, max_mb: int = 5):
        self.max_mb = max_mb

    def __call__(self, file):
        file_size_validator(file, self.max_mb)

    def __eq__(self, other):
        return isinstance(other, MaxImageSizeValidator) and self.max_mb == other.max_mb
