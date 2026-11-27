from django.urls import include, path

urlpatterns = [
    path("api/notifications/", include("notifications.urls")),
]
