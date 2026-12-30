"""مبدل URL اختصاصی برای اسلاگ فارسی/انگلیسی."""
from django.urls import register_converter


class UnicodeSlugConverter:
    """اسلاگ با پشتیبانی کامل از حروف فارسی (به‌علاوه انگلیسی و ارقام)."""

    regex = r"[^/]+"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value) -> str:
        return str(value)


register_converter(UnicodeSlugConverter, "fslug")
