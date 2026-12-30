from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("", views.chat_page, name="page"),
    path("api/send/", views.api_send, name="api-send"),
    path("api/poll/", views.api_poll, name="api-poll"),
    path("api/close/", views.api_close, name="api-close"),
    # API اپراتورها (استفاده در پنل مدیریت)
    path("operator/api/sessions/", views.api_operator_sessions, name="op-sessions"),
    path("operator/api/sessions/<int:session_id>/", views.api_operator_messages, name="op-messages"),
    path("operator/api/sessions/<int:session_id>/send/", views.api_operator_send, name="op-send"),
    path("operator/api/sessions/<int:session_id>/close/", views.api_operator_close, name="op-close"),
]
