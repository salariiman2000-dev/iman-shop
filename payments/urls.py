from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("zibal/callback/", views.zibal_callback, name="zibal-callback"),
    path("result/<str:number>/", views.payment_result, name="result"),
]
