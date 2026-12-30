"""ویوهای پشتیبانی مشتری."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.ratelimit import rate_limit
from notifications.services import send_email

from .forms import TicketCreateForm, TicketReplyForm
from .models import OperatorProfile, Ticket, TicketMessage


@require_GET
def help_center(request):
    """مرکز راهنما + وضعیت اپراتورها + لینک چت."""
    return render(request, "support/help.html", {
        "operators_online": OperatorProfile.online_count(),
        "breadcrumbs": [{"title": "پشتیبانی", "url": None}],
    })


@rate_limit("ticket_new", limit=5, seconds=600)
@require_http_methods(["GET", "POST"])
def ticket_create(request):
    if not request.user.is_authenticated:
        messages.info(request, "برای ثبت تیکت وارد شوید.")
        return redirect("accounts:login")
    if not request.user.email_verified:
        messages.info(request, "ابتدا ایمیل خود را تأیید کنید.")
        return redirect("accounts:verify-pending")

    form = TicketCreateForm()
    if request.method == "POST":
        form = TicketCreateForm(request.POST, request.FILES)
        if form.is_valid():
            order = None
            order_number = form.cleaned_data.get("order_number", "").strip().upper()
            if order_number:
                order = request.user.orders.filter(number=order_number).first()
                if order is None:
                    form.add_error("order_number", "سفارشی با این شماره برای شما ثبت نشده است.")

            if form.is_valid():
                ticket = Ticket.objects.create(
                    user=request.user,
                    subject=form.cleaned_data["subject"],
                    category=form.cleaned_data["category"],
                    priority=form.cleaned_data["priority"],
                    order=order,
                )
                TicketMessage.objects.create(
                    ticket=ticket, sender=request.user,
                    body=form.cleaned_data["body"],
                    attachment=form.cleaned_data.get("attachment") or "",
                )
                send_email(
                    to=request.user.email,
                    template="ticket_created",
                    subject=f"تیکت {ticket.code} ثبت شد",
                    context={"user": request.user, "ticket": ticket},
                )
                messages.success(request, f"تیکت {ticket.code} با موفقیت ثبت شد.")
                return redirect("support:ticket-detail", code=ticket.code)

    return render(request, "support/ticket_form.html", {
        "form": form,
        "title": "ثبت درخواست جدید",
        "breadcrumbs": [
            {"title": "پشتیبانی", "url": "/support/"},
            {"title": "تیکت جدید", "url": None},
        ],
    })


@require_GET
def ticket_list(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    tickets = request.user.tickets.order_by("-updated_at")
    return render(request, "support/ticket_list.html", {"tickets": tickets})


@require_http_methods(["GET", "POST"])
def ticket_detail(request, code):
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    ticket = get_object_or_404(Ticket, code=code, user=request.user)
    messages_list = ticket.messages.select_related("sender").order_by("created_at")

    form = TicketReplyForm()
    if request.method == "POST" and ticket.status != "closed":
        form = TicketReplyForm(request.POST, request.FILES)
        if form.is_valid():
            TicketMessage.objects.create(
                ticket=ticket, sender=request.user,
                body=form.cleaned_data["body"],
                attachment=form.cleaned_data.get("attachment") or "",
            )
            ticket.status = "open"
            ticket.save(update_fields=["status", "updated_at"])
            # اطلاع به اپراتور پاسخگو
            if ticket.assigned_to:
                send_email(
                    to=ticket.assigned_to.email,
                    template="ticket_user_replied",
                    subject=f"پاسخ جدید در تیکت {ticket.code}",
                    context={"user": ticket.assigned_to, "ticket": ticket},
                )
            messages.success(request, "پاسخ شما ثبت شد.")
            return redirect("support:ticket-detail", code=code)

    return render(request, "support/ticket_detail.html", {
        "ticket": ticket,
        "messages": messages_list,
        "form": form,
    })


@require_POST
def ticket_rate(request, code):
    """نظرسنجی رضایت پس از بسته‌شدن تیکت."""
    if not request.user.is_authenticated:
        return redirect("accounts:login")

    ticket = get_object_or_404(Ticket, code=code, user=request.user)
    try:
        rating = max(1, min(5, int(request.POST.get("rating", 0))))
    except ValueError:
        rating = 0
    if rating and ticket.status == "closed" and ticket.rating is None:
        ticket.rating = rating
        ticket.rating_comment = request.POST.get("comment", "")[:300]
        ticket.save(update_fields=["rating", "rating_comment"])
        messages.success(request, "نظر شما ثبت شد؛ سپاس از بازخوردتان!")
    return redirect("support:ticket-detail", code=code)
