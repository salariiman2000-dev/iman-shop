from django.urls import path

from . import views

app_name = "categories"

urlpatterns = [
    path("<fslug:slug>/", views.category_detail, name="detail"),
]
