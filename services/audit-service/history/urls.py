from django.urls import path

from . import views

urlpatterns = [
    path("", views.DayHistoryView.as_view()),
    path("health/", views.HealthView.as_view()),
    path("mine/", views.MyHistoryView.as_view()),
    path("resource/<uuid:resource_id>/", views.ResourceHistoryView.as_view()),
]
