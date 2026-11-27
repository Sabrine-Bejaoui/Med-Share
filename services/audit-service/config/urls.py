from django.urls import include, path

urlpatterns = [
    path("api/history/", include("history.urls")),
]
