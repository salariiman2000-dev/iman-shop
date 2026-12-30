from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [
    path("product/<fslug:slug>/", views.create_review, name="create"),
    path("helpful/<int:pk>/", views.review_helpful, name="helpful"),
    path("report/<int:pk>/", views.review_report, name="report"),
    path("question/<fslug:slug>/", views.create_question, name="question"),
    path("answer/<int:pk>/", views.create_answer, name="answer"),
]
