from django.urls import include, path

urlpatterns = [
    path("api/requests/", include("donation_requests.urls")),
]
