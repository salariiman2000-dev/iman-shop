"""سیگنال‌های حساب کاربری."""
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver


@receiver(user_logged_in)
def on_user_logged_in(sender, request, user, **kwargs):
    """پس از ورود: ثبت نشست و ادغام سبد خرید مهمان."""
    from .services import register_session

    if request:
        register_session(request, user)
