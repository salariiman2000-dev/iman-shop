"""تنظیمات محیط تولید — امنیت سخت‌گیرانه."""
import sys
import os
from .base import *  # noqa: F401,F403
from .base import SECRET_KEY

DEBUG = False

if not SECRET_KEY or SECRET_KEY == "django-insecure-dev-only-key-change-me-in-env":
    raise RuntimeError(
        "برای محیط تولید، DJANGO_SECRET_KEY معتبر در فایل .env الزامی است."
    )

# --- کوکی‌های امن ---
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# --- هدرهای امنیتی ---
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = "DENY"
SECURE_SSL_REDIRECT = False

# تشخیص HTTPS اصلی درخواست پشت پراکسی Altare

SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# --- کش دیتابیسی برای محدودسازی نرخ درخواست ---
CACHES["default"] = {  # noqa: F405
    "BACKEND": "django.core.cache.backends.db.DatabaseCache",
    "LOCATION": "iman_cache",
    "KEY_PREFIX": "iman",
}
if "test" in sys.argv:
    # در اجرای تست، کش در حافظه سبک‌تر است
    CACHES["default"] = {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "iman-test",
    }


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "loggers": {
        "django.security": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    },
}



STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": os.environ.get("S3_BUCKET"),
            "endpoint_url": (
                os.environ.get("AWS_ENDPOINT_URL_S3")
                or os.environ.get("S3_ENDPOINT")
            ),
            "region_name": (
                os.environ.get("AWS_REGION")
                or os.environ.get("S3_REGION", "auto")
            ),
            "addressing_style": "path",
            "addressing_style": "path",
            "querystring_auth": True,
            "querystring_expire": 3600,
            "default_acl": None,
            "file_overwrite": False,
        },
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}