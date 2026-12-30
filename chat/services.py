"""منطق چت: انتساب اپراتور و مدیریت جلسه‌ها."""
import logging

from django.db.models import Count, Q
from django.utils import timezone

from notifications.services import send_email

from .models import ChatSession

logger = logging.getLogger("iman.chat")


def get_or_create_session(user, order=None) -> ChatSession:
    """جلسه فعال کاربر؛ در صورت نبود، ایجاد می‌شود."""
    session = (
        ChatSession.objects.filter(user=user, status__in=["waiting", "open"])
        .order_by("-last_message_at").first()
    )
    if session is None:
        session = ChatSession.objects.create(user=user, order=order)
        _notify_operators(session)
    elif order is not None and session.order_id != order.pk:
        session.order = order
        session.save(update_fields=["order"])
    return session


def _notify_operators(session: ChatSession) -> None:
    """اطلاع‌رسانی ایمیلی به اپراتورها (بدون پیامک)."""
    from support.models import OperatorProfile

    operators = OperatorProfile.objects.filter(
        is_support_operator=True, user__is_active=True,
    ).select_related("user")
    for operator in operators:
        send_email(
            to=operator.user.email,
            template="chat_new_session",
            subject="گفتگوی جدید در پشتیبانی آنلاین",
            context={"user": operator.user, "session": session},
            log_key=f"chat_notify:{session.pk}:{operator.user.pk}",
        )


def auto_assign_operator(session: ChatSession) -> bool:
    """انتساب خودکار به اپراتور آنلاین با کمترین جلسات فعال."""
    if session.operator_id is not None:
        return True

    from support.models import OperatorProfile

    candidates = (
        OperatorProfile.objects.filter(is_online=True, is_support_operator=True,
                                       user__is_active=True)
        .annotate(active_chats=Count(
            "user__operator_chats",
            filter=Q(user__operator_chats__status__in=["waiting", "open"]),
        ))
        .order_by("active_chats")
    )
    for candidate in candidates:
        if candidate.active_chats < candidate.max_chats:
            session.operator = candidate.user
            session.status = ChatSession.STATUS_OPEN
            session.save(update_fields=["operator", "status"])
            return True
    return False


def close_session(session: ChatSession, by_user: bool) -> None:
    session.status = ChatSession.STATUS_CLOSED
    session.closed_at = timezone.now()
    session.save(update_fields=["status", "closed_at"])
    logger.info("چت %s بسته شد", session.pk)


def push_message(session: ChatSession, sender, text: str, attachment=None) -> "ChatMessage":
    from .models import ChatMessage

    message = ChatMessage.objects.create(
        session=session, sender=sender, text=text[:2000],
        attachment=attachment or "",
        is_from_operator=session.operator_id is not None and sender.pk == session.operator_id,
    )
    session.last_message_at = message.created_at
    session.save(update_fields=["last_message_at"])
    return message
