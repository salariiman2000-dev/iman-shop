from django.urls import path

from . import panel_views

app_name = "loyalty"

urlpatterns = [
    path("", panel_views.loyalty_view, name="panel-loyalty"),
]
