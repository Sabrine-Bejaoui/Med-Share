from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

from medshare_common.photos import MEDIA_PATTERN

urlpatterns = [
    path("api/medications/", include("medications.urls")),
    # Photos : servies par Django en développement (Nginx en production).
    # Noms de fichiers aléatoires (UUID), images sans métadonnées.
    re_path(rf"^api/medications/media/(?P<path>{MEDIA_PATTERN})$",
            serve, {"document_root": settings.MEDIA_ROOT}),
]
