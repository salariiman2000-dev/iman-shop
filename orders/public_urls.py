"""URLهای عمومی سفارش: پیگیری و جزئیات سفارش کاربر."""
from django.urls import path

from . import public_views, views

app_name = "tracking"

urlpatterns = [
    path("track/", views.track_order, name="track"),
    path("<str:number>/", public_views.order_detail, name="detail"),
    path("<str:number>/cancel/", public_views.order_cancel, name="cancel"),
]
