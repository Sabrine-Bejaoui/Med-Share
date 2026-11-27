from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .cassandra_db import ping


def make_health_view(service_name: str):
    """Vue GET /health/ : état du service et de Cassandra (200 ou 503)."""

    class HealthView(APIView):
        authentication_classes = []
        permission_classes = [AllowAny]

        def get(self, request):
            up = ping()
            return Response(
                {"service": service_name, "cassandra": "up" if up else "down"},
                status=status.HTTP_200_OK if up else status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    return HealthView
