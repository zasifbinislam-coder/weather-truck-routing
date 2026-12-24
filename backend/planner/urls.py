from django.urls import path

from . import views

urlpatterns = [
    path("api/places", views.places),
    path("api/plan", views.plan),
    path("", views.index),
]
