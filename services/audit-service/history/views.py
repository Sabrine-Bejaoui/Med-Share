from datetime import date

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from medshare_common.permissions import HasRole, IsActiveUser
from medshare_common.roles import ADMIN, PHARMACIST
from medshare_common.views import make_health_view

from . import services

HealthView = make_health_view("audit-service")
IsStaff = HasRole(ADMIN, PHARMACIST)


class DayFilter(serializers.Serializer):
    day = serializers.DateField(required=False)


class DayHistoryView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        f = DayFilter(data=request.query_params)
        f.is_valid(raise_exception=True)
        day = (f.validated_data.get("day") or date.today()).isoformat()
        items = services.visible_for(request.user, services.by_day(day))
        return Response({"day": day, "count": len(items), "results": items})


class ResourceHistoryView(APIView):
    permission_classes = [IsStaff]

    def get(self, request, resource_id):
        items = services.visible_for(request.user, services.by_resource(str(resource_id)))
        return Response({"count": len(items), "results": items})


class MyHistoryView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request):
        items = services.for_user(str(request.user.id))
        return Response({"count": len(items), "results": items})
