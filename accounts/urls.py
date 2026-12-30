"""URLهای عمومی حساب کاربری."""
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("verify/<uuid:token>/", views.verify_email_view, name="verify-email"),
    path("verify-pending/", views.verify_pending_view, name="verify-pending"),
    path("password-reset/", views.password_reset_request_view, name="password-reset"),
    path("password-reset/<uuid:token>/", views.password_reset_confirm_view, name="password-reset-confirm"),
]
