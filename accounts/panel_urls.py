"""URLهای پنل کاربر — بخش‌های مشترک سایر اپ‌ها از سطح ریشه include می‌شوند."""
from django.urls import path

from . import panel_views

app_name = "panel"

urlpatterns = [
    path("", panel_views.panel_home, name="panel"),
    path("profile/", panel_views.profile_view, name="panel-profile"),
    path("password/", panel_views.change_password_view, name="panel-password"),
    path("addresses/", panel_views.address_list, name="panel-addresses"),
    path("addresses/add/", panel_views.address_create, name="panel-address-add"),
    path("addresses/<int:pk>/edit/", panel_views.address_edit, name="panel-address-edit"),
    path("addresses/<int:pk>/delete/", panel_views.address_delete, name="panel-address-delete"),
    path("sessions/", panel_views.session_list, name="panel-sessions"),
    path("sessions/<int:pk>/logout/", panel_views.session_logout, name="panel-session-logout"),
    path("sessions/logout-others/", panel_views.session_logout_others, name="panel-logout-others"),
    path("wishlist/", panel_views.wishlist_list, name="panel-wishlist"),
    path("wishlist/<int:product_id>/toggle/", panel_views.wishlist_toggle, name="wishlist-toggle"),
    path("recent/", panel_views.recently_viewed_list, name="panel-recent"),
    path("export/", panel_views.export_data, name="panel-export"),
    path("delete/", panel_views.delete_account, name="panel-delete"),
]
