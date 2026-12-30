from django.urls import path

from . import panel_views

app_name = "orderspanel"

urlpatterns = [
    path("", panel_views.panel_orders, name="panel-orders"),
]
