"""تنظیمات پایه پروژه ایمان — مقادیر حساس از متغیرهای محیطی خوانده می‌شوند."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def env(key: str, default=None):
    """خواندن متغیر محیطی به‌صورت رشته یا None."""
    value = os.getenv(key, default)
    return value if value not in ("", None) else default


def env_bool(key: str, default: bool = False) -> bool:
    return str(env(key, str(default))).strip().lower() in ("1", "true", "yes", "on")


def env_int(key: str, default: int = 0) -> int:
    try:
        return int(str(env(key, str(default))).strip())
    except (TypeError, ValueError):
        return default


def env_list(key: str, default: str = "") -> list:
    raw = env(key, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# ----------------------------------------------------------------------------
# هسته امنیتی
# ----------------------------------------------------------------------------
SECRET_KEY = env("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    # در محیط توسعه کلید پیش‌فرض؛ در تولید حتماً از .env مقدار واقعی داده شود.
    SECRET_KEY = "django-insecure-dev-only-key-change-me-in-env"

DEBUG = env_bool("DJANGO_DEBUG", False)

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

CSRF_TRUSTED_ORIGINS = [origin for origin in env_list("CSRF_TRUSTED_ORIGINS") if origin]

# ----------------------------------------------------------------------------
# اپ‌ها
# ----------------------------------------------------------------------------
LOCAL_APPS = [
    "core",
    "seo",
    "accounts",
    "categories",
    "brands",
    "products",
    "cart",
    "orders",
    "payments",
    "discounts",
    "marketing",
    "loyalty",
    "wallet",
    "reviews",
    "search",
    "support",
    "chat",
    "blog",
    "pages",
    "notifications",
    "dashboard",
    "reports",
]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    *LOCAL_APPS,
]


MIDDLEWARE = [
    "core.middleware.ProxyDebugMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]



ROOT_URLCONF = "iman_shop.urls"

# اپ‌های accounts و orders به‌صورت عمدی در دو پیشوند مختلف (عمومی/پنل) با
# namespace مشترک include شده‌اند؛ نام URLها در هر دو یکتاست، پس هشدار W005 بی‌اثر است.
SILENCED_SYSTEM_CHECKS = ["urls.W005"]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "iman_shop.wsgi.application"

# ----------------------------------------------------------------------------
# پایگاه داده — PostgreSQL
# ----------------------------------------------------------------------------
# --- پایگاه داده -------------------------------------------------------------
# پیش‌فرض: SQLite — بدون هیچ تنظیم اضافه، بلافاصله اجرا می‌شود (مناسب توسعه).
# برای PostgreSQL (توصیه‌شده برای محیط تولید): کافی است POSTGRES_DB را در ‎.env‎
# تنظیم کنید؛ پروژه به‌طور خودکار به PostgreSQL سوئیچ می‌شود.
if env("POSTGRES_DB", ""):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB", "iman_shop"),
            "USER": env("POSTGRES_USER", "iman"),
            "PASSWORD": env("POSTGRES_PASSWORD", ""),
            "HOST": env("POSTGRES_HOST", "127.0.0.1"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
            "OPTIONS": {"connect_timeout": 10},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {
                # جلوگیری از خطای database is locked در درخواست‌های همزمان
                "timeout": 20,
                # WAL: اجازه خواندن همزمان با نوشتن (کارایی چت و polling)
                "init_command": (
                    "PRAGMA journal_mode=WAL;"
                    "PRAGMA synchronous=NORMAL;"
                    "PRAGMA foreign_keys=ON;"
                ),
            },
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

# ----------------------------------------------------------------------------
# احراز هویت
# ----------------------------------------------------------------------------
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "panel:panel"
LOGOUT_REDIRECT_URL = "accounts:login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# سیاست رمز عبور اختصاصی پروژه (در فرم‌ها اعمال می‌شود)
PASSWORD_MIN_LENGTH = 8

SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # دو هفته
SESSION_COOKIE_HTTPONLY = True

# ----------------------------------------------------------------------------
# زبان و زمان
# ----------------------------------------------------------------------------
LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True

# ----------------------------------------------------------------------------
# فایل‌های ایستا و رسانه
# ----------------------------------------------------------------------------
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

# ----------------------------------------------------------------------------
# ایمیل — همه اعلان‌ها فقط از طریق ایمیل ارسال می‌شوند
# ----------------------------------------------------------------------------
if env("EMAIL_BACKEND", "console") == "smtp":
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "فروشگاه ایمان <no-reply@localhost>")
SUPPORT_EMAIL = env("SUPPORT_EMAIL", "support@localhost")
EMAIL_TIMEOUT = 15

# ----------------------------------------------------------------------------
# درگاه پرداخت زیبال
# ----------------------------------------------------------------------------
ZIBAL_MERCHANT = env("ZIBAL_MERCHANT", "zibal")
ZIBAL_CURRENCY = env("ZIBAL_CURRENCY", "toman")  # toman | rial
ZIBAL_REQUEST_URL = "https://gateway.zibal.ir/v1/request"
ZIBAL_VERIFY_URL = "https://gateway.zibal.ir/v1/verify"
ZIBAL_START_URL = "https://gateway.zibal.ir/start/{track_id}"

# ----------------------------------------------------------------------------
# تنظیمات سایت و مالی
# ----------------------------------------------------------------------------
SITE_NAME = "ایمان"
SITE_URL = env("SITE_URL", "http://127.0.0.1:8000").rstrip("/")

# مالیات بر ارزش افزوده (درصد) — در تنظیمات پنل مدیریت قابل تغییر است
TAX_RATE = 10
# هزینه ارسال عادی (تومان) — در پنل مدیریت قابل تغییر است
SHIPPING_COST = 45_000
# ارسال رایگان برای سفارش‌های بالای این مبلغ (تومان)
FREE_SHIPPING_THRESHOLD = 5_000_000
# هزینه ارسال فوری (تومان)
EXPRESS_SHIPPING_COST = 90_000

# ----------------------------------------------------------------------------
# باشگاه مشتریان
# ----------------------------------------------------------------------------
# هر X تومان خرید یک امتیاز
LOYALTY_POINTS_PER_TOMAN = 50_000
# ارزش هر امتیاز هنگام استفاده (تومان)
LOYALTY_POINT_VALUE = 1_000
# حداکثر درصدی از مبلغ سفارش که می‌توان با امتیاز پرداخت کرد
LOYALTY_MAX_REDEEM_PERCENT = 20

# ----------------------------------------------------------------------------
# جستجو
# ----------------------------------------------------------------------------
SEARCH_SUGGEST_LIMIT = env_int("SEARCH_SUGGEST_LIMIT", 6)

# ----------------------------------------------------------------------------
# کش و محدودسازی نرخ درخواست
# ----------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "iman-default",
    }
}

# ----------------------------------------------------------------------------
# لاگ‌گیری (بدون اطلاعات حساس)
# ----------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {"level": "WARNING"},
        "iman": {"level": "INFO"},
    },
}

# ----------------------------------------------------------------------------
# امنیت فایل آپلودی مجاز
# ----------------------------------------------------------------------------
ALLOWED_IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
ALLOWED_VIDEO_EXTENSIONS = ["mp4", "webm", "mov"]
MAX_IMAGE_SIZE_MB = 5
MAX_VIDEO_SIZE_MB = 20
