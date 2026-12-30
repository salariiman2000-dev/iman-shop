from django.urls import path

from . import panel_views

app_name = "supportpanel"

urlpatterns = [
    path("", panel_views.panel_tickets_redirect, name="panel-tickets"),
]
