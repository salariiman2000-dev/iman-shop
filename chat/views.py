"""ویوهای چت آنلاین — کاربر و اپراتور (API با polling)."""
import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from core.ratelimit import rate_limit
from core.utils.validators import image_extension_validator, MaxImageSizeValidator

from .models import ChatSession
from .services import (
    auto_assign_operator,
    close_session,
    get_or_create_session,
    push_message,
)


def _chat_context(session: ChatSession) -> dict:
    from support.models import OperatorProfile

    return {
        "session_id": session.pk,
        "status": session.status,
        "operator_name": session.operator.full_name if session.operator else None,
        "operators_online": OperatorProfile.online_count(),
    }


def chat_page(request):
    """صفحه چت مشتری — با پارامتر ?order=NUM به سفارش متصل می‌شود."""
    if not request.user.is_authenticated:
        messages.info(request, "برای گفتگوی آنلاین وارد شوید.")
        from django.shortcuts import redirect

        return redirect("accounts:login")

    order = None
    order_number = (request.GET.get("order") or "").strip().upper()
    if order_number:
        order = request.user.orders.filter(number=order_number).first()

    session = get_or_create_session(request.user, order=order)
    context = _chat_context(session)
    context.update({
        "messages": [m.as_dict() for m in session.messages.all()],
        "page_title": "پشتیبانی آنلاین",
    })
    return render(request, "chat/chat.html", context)


@rate_limit("chat_send", limit=30, seconds=60)
@require_POST
def api_send(request):
    """ارسال پیام توسط مشتری."""
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login"}, status=401)

    data = _body_data(request)
    text = str(data.get("text", "")).strip()
    attachment = request.FILES.get("attachment")
    if not text and not attachment:
        return JsonResponse({"ok": False, "error": "متن پیام خالی است."}, status=400)
    if attachment:
        try:
            image_extension_validator(attachment)
            MaxImageSizeValidator(max_mb=5)(attachment)
        except Exception as err:
            return JsonResponse({"ok": False, "error": str(err)}, status=400)

    session = get_or_create_session(request.user)
    message = push_message(session, request.user, text, attachment)
    auto_assign_operator(session)  # تلاش برای اتصال اپراتور
    return JsonResponse({"ok": True, "message": message.as_dict()})


@require_GET
def api_poll(request):
    """دریافت پیام‌های جدید مشتری از شناسه آخرین پیام."""
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login"}, status=401)

    session = get_or_create_session(request.user)
    try:
        since = int(request.GET.get("since", "0"))
    except ValueError:
        since = 0

    new_messages = session.messages.filter(pk__gt=since)
    context = _chat_context(session)
    context.update({
        "ok": True,
        "messages": [m.as_dict() for m in new_messages],
    })
    return JsonResponse(context)


@require_POST
def api_close(request):
    """بستن گفتگو توسط مشتری."""
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login"}, status=401)

    session = get_or_create_session(request.user)
    close_session(session, by_user=True)
    return JsonResponse({"ok": True})


# ----------------------------------------------------------------------------
# API اپراتور (پنل مدیریت)
# ----------------------------------------------------------------------------
def _operator_required(request):
    return (
        request.user.is_authenticated
        and request.user.is_staff
        and request.user.operator_profile.is_support_operator
    )


@require_GET
def api_operator_sessions(request):
    """لیست جلسات برای اپراتور."""
    if not _operator_required(request):
        return JsonResponse({"ok": False, "error": "دسترسی ندارید."}, status=403)

    sessions = (
        ChatSession.objects.filter(status__in=["waiting", "open"])
        .select_related("user", "order")
        .order_by("-last_message_at")[:50]
    )
    data = []
    for session in sessions:
        unread = session.messages.filter(is_from_operator=False, read_by_operator=False).count()
        data.append({
            "id": session.pk,
            "user": session.user.full_name,
            "status": session.status,
            "status_label": session.get_status_display(),
            "order": session.order.number if session.order else "",
            "unread": unread,
            "last_message_at": session.last_message_at.isoformat(),
        })
    return JsonResponse({"ok": True, "sessions": data})


@require_GET
def api_operator_messages(request, session_id):
    """پیام‌های یک جلسه برای اپراتور + تحویل جلسه به اپراتور."""
    if not _operator_required(request):
        return JsonResponse({"ok": False, "error": "دسترسی ندارید."}, status=403)

    session = get_object_or_404(
        ChatSession.objects.select_related("user"), pk=session_id,
    )
    if session.operator_id is None:
        session.operator = request.user
        session.status = ChatSession.STATUS_OPEN
        session.save(update_fields=["operator", "status"])
    elif session.operator_id != request.user.pk and not request.user.is_superuser:
        return JsonResponse({"ok": False, "error": "این گفتگو متعلق به اپراتور دیگری است."},
                            status=403)

    # علامت خواندن پیام‌های مشتری
    session.messages.filter(is_from_operator=False, read_by_operator=False) \
        .update(read_by_operator=True)

    try:
        since = int(request.GET.get("since", "0"))
    except ValueError:
        since = 0
    msgs = session.messages.filter(pk__gt=since)
    return JsonResponse({
        "ok": True,
        "session": {
            "id": session.pk,
            "user": session.user.full_name,
            "email": session.user.email,
            "order": session.order.number if session.order else "",
            "status": session.status,
        },
        "messages": [m.as_dict() for m in msgs],
    })


@rate_limit("chat_send_op", limit=60, seconds=60)
@require_POST
def api_operator_send(request, session_id):
    """ارسال پیام اپراتور (با پشتیبانی پاسخ‌های آماده)."""
    if not _operator_required(request):
        return JsonResponse({"ok": False, "error": "دسترسی ندارید."}, status=403)

    session = get_object_or_404(ChatSession, pk=session_id)
    if session.status == "closed":
        return JsonResponse({"ok": False, "error": "این گفتگو بسته است."}, status=400)

    data = _body_data(request)
    text = str(data.get("text", "")).strip()
    canned_id = data.get("canned_id")
    if canned_id:
        from support.models import CannedResponse

        canned = CannedResponse.objects.filter(pk=canned_id, is_active=True).first()
        if canned:
            text = canned.body
    if not text:
        return JsonResponse({"ok": False, "error": "متن پیام خالی است."}, status=400)

    if session.operator_id is None:
        session.operator = request.user
        session.status = ChatSession.STATUS_OPEN
        session.save(update_fields=["operator", "status"])

    message = push_message(session, request.user, text)
    return JsonResponse({"ok": True, "message": message.as_dict()})


@require_POST
def api_operator_close(request, session_id):
    """بستن جلسه توسط اپراتور."""
    if not _operator_required(request):
        return JsonResponse({"ok": False, "error": "دسترسی ندارید."}, status=403)

    session = get_object_or_404(ChatSession, pk=session_id)
    close_session(session, by_user=False)
    return JsonResponse({"ok": True})


def _json_body(request) -> dict:
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _body_data(request) -> dict:
    """بدنه درخواست: JSON یا فرم (هر دو پشتیبانی می‌شوند)."""
    if "json" in (request.headers.get("Content-Type") or ""):
        return _json_body(request)
    return request.POST.dict()
