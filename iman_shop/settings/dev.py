"""تنظیمات محیط توسعه."""
from .base import *  # noqa: F401,F403
from .base import BASE_DIR, env_bool

DEBUG = True
ALLOWED_HOSTS = ["*"]

# ایمیل در کنسول چاپ می‌شود تا بدون SMTP هم جریان‌ها قابل آزمایش باشند
# EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# ابزار دیباگ داخلی جنگو (صفحات خطای توسعه‌ای)
if env_bool("DJANGO_SHOW_DEBUG_TOOLBAR", False):
    try:
        import debug_toolbar  # noqa: F401
        INSTALLED_APPS += ["debug_toolbar"]  # noqa: F405
        MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # noqa: F405
    except ImportError:
        pass

INTERNAL_IPS = ["127.0.0.1"]
