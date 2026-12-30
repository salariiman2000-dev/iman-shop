from django.urls import path

from . import panel_views

app_name = "wallet"

urlpatterns = [
    path("", panel_views.wallet_view, name="panel-wallet"),
]
