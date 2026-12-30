"""ثبت لاگ فعالیت مدیران."""
import logging

logger = logging.getLogger("iman.dashboard")

from .models import AdminActivityLog
from .permissions import get_client_ip


def log_activity(request, action: str, *, model_name: str = "", obj=None,
                 details: str = "") -> None:
    """ثبت امن عملیات حساس (بدون داده حساس)."""
    AdminActivityLog.objects.create(
        user=request.user if request.user.is_authenticated else None,
        action=action,
        model_name=model_name or (obj.__class__.__name__ if obj else ""),
        object_repr=str(obj)[:200] if obj else "",
        object_id=str(getattr(obj, "pk", "") or ""),
        details=details[:1000],
        ip_address=get_client_ip(request),
    )
    logger.info(
        "فعالیت %s توسط %s روی %s",
        action, getattr(request.user, "email", "-"), str(obj)[:50] if obj else "-",
    )
