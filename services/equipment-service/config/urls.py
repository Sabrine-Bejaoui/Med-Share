from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

from medshare_common.photos import MEDIA_PATTERN

urlpatterns = [
    path("api/equipment/", include("equipment.urls")),
    re_path(rf"^api/equipment/media/(?P<path>{MEDIA_PATTERN})$",
            serve, {"document_root": settings.MEDIA_ROOT}),
]
