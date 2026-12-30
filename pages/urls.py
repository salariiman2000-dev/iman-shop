from django.urls import path

from . import views

app_name = "pages"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("terms/", views.page_view, {"slug": "terms"}, name="terms"),
    path("privacy/", views.page_view, {"slug": "privacy"}, name="privacy"),
    path("developer/", views.developer, name="developer"),
    path("p/<fslug:slug>/", views.page_view, name="page"),
]
