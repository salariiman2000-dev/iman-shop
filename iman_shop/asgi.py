"""نقطه ورود ASGI."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "iman_shop.settings.prod")

application = get_asgi_application()
