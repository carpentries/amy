from django.urls import path

from src.pretix import views

urlpatterns = [
    path("", views.pretix_webhook, name="pretix_webhook"),
]
