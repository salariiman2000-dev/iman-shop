from django.urls import path

from . import views

app_name = "search"

urlpatterns = [
    path("", views.search, name="search"),
    path("api/suggest/", views.api_suggest, name="suggest"),
    path("image/", views.image_search, name="image-search"),
    path("history/clear/", views.clear_history, name="clear-history"),
]
