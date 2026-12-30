"""URLهای پشتیبانی."""
from django.urls import path

from . import views

app_name = "support"

urlpatterns = [
    path("", views.help_center, name="help"),
    path("tickets/", views.ticket_list, name="ticket-list"),
    path("tickets/new/", views.ticket_create, name="ticket-create"),
    path("tickets/<str:code>/", views.ticket_detail, name="ticket-detail"),
    path("tickets/<str:code>/rate/", views.ticket_rate, name="ticket-rate"),
]
