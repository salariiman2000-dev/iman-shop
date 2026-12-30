"""لینک بخش تیکت‌ها در پنل کاربر."""
from django.http import HttpResponse
from django.shortcuts import redirect


def panel_tickets_redirect(request):
    from django.urls import reverse

    return redirect(reverse("support:ticket-list"))
