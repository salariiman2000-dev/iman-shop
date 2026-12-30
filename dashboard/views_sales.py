"""مدیریت فروش و پشتیبانی: سفارش، تیکت، نظر، کاربر و چت اپراتور."""
from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import AccountDeletionRequest, User
from chat.models import ChatSession
from orders.models import Order
from orders.services import cancel_order, change_status
from payments.models import Payment, Refund
from products.models import Product
from reviews.models import Question, Review
from support.models import CannedResponse, Ticket, TicketMessage
from wallet.services import credit_wallet, debit_wallet

from .audit import log_activity
from .forms import OrderStatusForm, RefundForm, WalletCreditForm
from .permissions import staff_required


# ----------------------------------------------------------------------------
# سفارش‌ها
# ----------------------------------------------------------------------------
@staff_required(perm="orders.view_order")
@require_GET
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("user", "coupon", "personal_coupon")
        .prefetch_related("items__product", "status_history__by", "payments",
                          "refunds", "point_transactions"),
        pk=order_id,
    )
    form = OrderStatusForm(order=order)
    refund_form = RefundForm(initial={"amount": order.payable_amount})
    return render(request, "dashboard/order/detail.html", {
        "order": order,
        "form": form,
        "refund_form": refund_form,
    })


@staff_required(perm="orders.change_order")
@require_POST
def order_change_status(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    form = OrderStatusForm(request.POST, order=order)
    if form.is_valid():
        new_status = form.cleaned_data["status"]
        tracking_code = form.cleaned_data.get("tracking_code", "").strip()
        note = form.cleaned_data.get("note", "")

        if new_status == Order.STATUS_CANCELED:
            try:
                cancel_order(order, by=request.user, note=note or "لغو توسط پشتیبانی")
            except Exception as err:
                messages.error(request, str(err))
                return redirect("dashboard:order-detail", order_id=order.pk)
        else:
            change_status(order, new_status, by=request.user, note=note)

        if tracking_code:
            order.tracking_code = tracking_code
            order.save(update_fields=["tracking_code"])

        log_activity(request, "status", obj=order,
                     details=f"تغییر وضعیت به {new_status}")
        messages.success(request, "وضعیت سفارش بروزرسانی و ایمیل مشتری ارسال شد.")
    else:
        for err in sum(form.errors.values(), []):
            messages.error(request, err)
    return redirect("dashboard:order-detail", order_id=order.pk)


@staff_required(perm="orders.change_order")
@require_POST
def order_refund(request, order_id):
    """ثبت بازپرداخت (ساختار کامل در دیتابیس ثبت می‌شود)."""
    order = get_object_or_404(Order, pk=order_id)
    form = RefundForm(request.POST)
    if form.is_valid():
        refund = Refund.objects.create(
            payment=order.payments.filter(status=Payment.STATUS_SUCCESS).first(),
            order=order, amount=form.cleaned_data["amount"],
            note=form.cleaned_data.get("note", ""),
            created_by=request.user,
            status=Refund.STATUS_PENDING,
        )
        log_activity(request, "finance", obj=refund,
                     details=f"ثبت بازپرداخت {refund.amount} برای {order.number}")
        messages.success(
            request,
            "بازپرداخت ثبت شد. واریز واقعی باید از پنل زیبال/بانک انجام و وضعیت آن بروزرسانی شود.",
        )
    return redirect("dashboard:order-detail", order_id=order.pk)


@staff_required(perm="payments.change_payment")
@require_POST
def refund_set_processed(request, refund_id):
    refund = get_object_or_404(Refund, pk=refund_id)
    new_status = request.POST.get("status", Refund.STATUS_PROCESSED)
    if new_status in dict(Refund.STATUS_CHOICES):
        from django.utils import timezone

        refund.status = new_status
        refund.processed_at = timezone.now()
        refund.save(update_fields=["status", "processed_at"])
        log_activity(request, "finance", obj=refund, details=f"وضعیت بازپرداخت: {new_status}")
    return redirect(request.META.get("HTTP_REFERER") or "/manage/")


# ----------------------------------------------------------------------------
# تیکت‌ها
# ----------------------------------------------------------------------------
@staff_required(perm="support.view_ticket")
@require_http_methods(["GET", "POST"])
def ticket_detail(request, ticket_id):
    ticket = get_object_or_404(
        Ticket.objects.select_related("user", "assigned_to", "order")
        .prefetch_related("messages__sender"),
        pk=ticket_id,
    )
    if request.method == "POST":
        body = request.POST.get("body", "").strip()
        canned_id = request.POST.get("canned_id")
        if canned_id:
            canned = CannedResponse.objects.filter(pk=canned_id).first()
            if canned:
                body = canned.body
        if body:
            TicketMessage.objects.create(
                ticket=ticket, sender=request.user, body=body, is_from_staff=True,
            )
            ticket.status = "answered"
            ticket.assigned_to = ticket.assigned_to or request.user
            ticket.save(update_fields=["status", "assigned_to", "updated_at"])
            from notifications.services import send_email

            send_email(
                to=ticket.user.email,
                template="ticket_replied",
                subject=f"پاسخ تیکت {ticket.code}",
                context={"user": ticket.user, "ticket": ticket},
            )
            log_activity(request, "update", obj=ticket, details="پاسخ به تیکت")
            messages.success(request, "پاسخ ثبت و ایمیلی شد.")
            return redirect("dashboard:ticket-detail", ticket_id=ticket.pk)
        messages.error(request, "متن پاسخ خالی است.")

    return render(request, "dashboard/ticket/detail.html", {
        "ticket": ticket,
        "canned": CannedResponse.objects.filter(is_active=True),
    })


@staff_required(perm="support.change_ticket")
@require_POST
def ticket_update(request, ticket_id):
    """تغییر وضعیت/اولویت/اپراتور تیکت."""
    ticket = get_object_or_404(Ticket, pk=ticket_id)
    status = request.POST.get("status")
    priority = request.POST.get("priority")
    assign_id = request.POST.get("assigned_to")
    if status in dict(Ticket.STATUS_CHOICES):
        ticket.status = status
        if status == "closed" and not ticket.closed_at:
            from django.utils import timezone

            ticket.closed_at = timezone.now()
            # نظرسنجی رضایت پس از بستن
            from notifications.services import send_email

            send_email(
                to=ticket.user.email,
                template="ticket_survey",
                subject=f"میزان رضایت شما از تیکت {ticket.code}",
                context={"user": ticket.user, "ticket": ticket},
                log_key=f"csat:{ticket.pk}",
            )
    if priority in dict(Ticket.PRIORITY_CHOICES):
        ticket.priority = priority
    if assign_id:
        operator = User.objects.filter(pk=assign_id, is_staff=True).first()
        if operator:
            ticket.assigned_to = operator
    ticket.save()
    log_activity(request, "update", obj=ticket, details="بروزرسانی تیکت")
    messages.success(request, "تیکت بروزرسانی شد.")
    return redirect("dashboard:ticket-detail", ticket_id=ticket.pk)


# ----------------------------------------------------------------------------
# نظرات و پرسش‌ها
# ----------------------------------------------------------------------------
@staff_required(perm="reviews.change_review")
@require_http_methods(["GET", "POST"])
def review_detail(request, review_id):
    review = get_object_or_404(
        Review.objects.select_related("product", "user", "order_item")
        .prefetch_related("attachments", "reports"),
        pk=review_id,
    )
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "approve":
            review.status = Review.STATUS_APPROVED
        elif action == "reject":
            review.status = Review.STATUS_REJECTED
        elif action == "reply":
            from django.utils import timezone

            review.reply = request.POST.get("reply", "")[:1000]
            review.replied_at = timezone.now()
        review.save()
        review.update_product_rating()
        log_activity(request, "status", obj=review, details=f"اقدام {action} روی نظر")
        messages.success(request, "انجام شد.")
        return redirect("dashboard:entity-list", key="reviews")

    return render(request, "dashboard/review/detail.html", {"review": review})


@staff_required(perm="reviews.change_question")
@require_http_methods(["GET", "POST"])
def question_detail(request, question_id):
    question = get_object_or_404(
        Question.objects.select_related("product", "user")
        .prefetch_related("answers__user"),
        pk=question_id,
    )
    if request.method == "POST":
        action = request.POST.get("action")
        if action in ("approve", "reject"):
            question.status = (
                Question.STATUS_APPROVED if action == "approve" else Question.STATUS_REJECTED
            )
            question.save()
        elif action == "answer":
            from reviews.models import Answer

            body = request.POST.get("body", "").strip()
            if body:
                Answer.objects.create(question=question, user=request.user,
                                      body=body, is_official=True)
                from notifications.services import send_email

                send_email(
                    to=question.user.email,
                    template="question_answered",
                    subject="پاسخ رسمی فروشگاه به پرسش شما",
                    context={"user": question.user, "question": question},
                )
        log_activity(request, "status", obj=question, details=f"اقدام {action}")
        return redirect("dashboard:entity-list", key="questions")

    return render(request, "dashboard/question/detail.html", {"question": question})


# ----------------------------------------------------------------------------
# کاربران
# ----------------------------------------------------------------------------
@staff_required(perm="accounts.view_user")
@require_http_methods(["GET", "POST"])
def user_detail(request, user_id):
    from dashboard.forms import UserAdminForm

    user = get_object_or_404(
        User.objects.prefetch_related("groups"), pk=user_id,
    )
    form = UserAdminForm(request.POST or None, instance=user)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_activity(request, "update", obj=user, details="ویرایش کاربر")
        messages.success(request, "اطلاعات کاربر ذخیره شد.")
        return redirect("dashboard:user-detail", user_id=user.pk)

    return render(request, "dashboard/user/detail.html", {
        "target_user": user,
        "form": form,
        "orders": user.orders.order_by("-created_at")[:10],
        "wallet_form": WalletCreditForm(),
        "deletion_request": getattr(user, "deletion_request", None),
    })


@staff_required(perm="wallet.change_walletaccount")
@require_POST
def user_wallet(request, user_id):
    """شارژ/برداشت کیف پول کاربر توسط اپراتور."""
    user = get_object_or_404(User, pk=user_id)
    form = WalletCreditForm(request.POST)
    if form.is_valid():
        amount = form.cleaned_data["amount"]
        description = form.cleaned_data.get("description") or "اقدام اپراتور پشتیبانی"
        if form.cleaned_data["kind"] == "credit":
            credit_wallet(user=user, amount=amount, kind="admin", description=description)
            messages.success(request, f"اعتبار {amount:,} تومانی اضافه شد.")
        else:
            if debit_wallet(user=user, amount=amount, description=description):
                messages.success(request, f"مبلغ {amount:,} تومان کسر شد.")
            else:
                messages.error(request, "موجودی کیف پول کافی نیست.")
        log_activity(request, "finance", obj=user,
                     details=f"تغییر کیف پول ({form.cleaned_data['kind']}): {amount}")
    return redirect("dashboard:user-detail", user_id=user.pk)


@staff_required(perm="accounts.change_user")
@require_POST
def user_verify_email(request, user_id):
    """تأیید دستی ایمیل کاربر."""
    user = get_object_or_404(User, pk=user_id)
    user.email_verified = True
    user.save(update_fields=["email_verified"])
    log_activity(request, "security", obj=user, details="تأیید دستی ایمیل")
    messages.success(request, "ایمیل کاربر تأیید شد.")
    return redirect("dashboard:user-detail", user_id=user.pk)


# ----------------------------------------------------------------------------
# چت اپراتور
# ----------------------------------------------------------------------------
@staff_required
@require_GET
def chat_console(request):
    """صفحه مدیریت چت‌های آنلاین."""
    sessions = (
        ChatSession.objects.filter(status__in=["waiting", "open"])
        .select_related("user", "operator", "order")
        .annotate(unread=Count(
            "messages",
            filter=Q(messages__is_from_operator=False, messages__read_by_operator=False),
        ))
        .order_by("-last_message_at")
    )
    return render(request, "dashboard/chat/console.html", {
        "sessions": sessions,
        "canned": CannedResponse.objects.filter(is_active=True),
    })
