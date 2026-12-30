from django.urls import path

from . import panel_views

app_name = "discounts"

urlpatterns = [
    path("", panel_views.my_coupons, name="panel-coupons"),
    path("gift-card/redeem/", panel_views.redeem_gift_card, name="redeem-gift-card"),
]
