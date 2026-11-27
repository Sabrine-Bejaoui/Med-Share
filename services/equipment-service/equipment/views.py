from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from medshare_common.internal import IsInternalService
from medshare_common.photos import all_photos, extract_photos, photo_url
from medshare_common.permissions import IsActiveUser, IsAdmin, IsDonor
from medshare_common.tunisia import GOVERNORATES
from medshare_common.views import make_health_view

from . import services
from .constants import CATEGORIES, CONDITIONS
from .serializers import (
    CatalogFilterSerializer, EquipmentPublishSerializer, RemoveSerializer,
    equipment_to_dict, summary_to_dict,
)

HealthView = make_health_view("equipment-service")


class MetaView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "categories": [{"code": k, "label": v} for k, v in CATEGORIES.items()],
            "conditions": [{"code": k, "label": v} for k, v in CONDITIONS.items()],
            "governorates": list(GOVERNORATES),
        })


class EquipmentListCreateView(APIView):
    def get_permissions(self):
        return [IsDonor()] if self.request.method == "POST" else [IsActiveUser()]

    def get(self, request):
        filters = CatalogFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = services.catalog(**filters.validated_data)
        results = [summary_to_dict(r) for r in rows]
        for item in results:
            item.pop("status", None)
        return Response({"count": len(results), "results": results})

    def post(self, request):
        serializer = EquipmentPublishSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        files = extract_photos(request)
        item = services.publish(request.user, dict(serializer.validated_data), files)
        return Response(
            {"message": "Annonce publiée : elle est visible dès maintenant.",
             "equipment": equipment_to_dict(item, request.user)},
            status=status.HTTP_201_CREATED,
        )


class MyEquipmentView(APIView):
    permission_classes = [IsDonor]

    def get(self, request):
        rows = services.items_of(request.user.id)
        return Response({"count": len(rows), "results": [summary_to_dict(r) for r in rows]})


class EquipmentDetailView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, item_id):
        return Response(equipment_to_dict(services.get_visible(item_id, request.user), request.user))


class WithdrawView(APIView):
    permission_classes = [IsDonor]

    def post(self, request, item_id):
        return Response(equipment_to_dict(services.withdraw(request.user, item_id), request.user))


class RemoveView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, item_id):
        serializer = RemoveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = services.remove_by_admin(request.user, item_id, serializer.validated_data["reason"])
        return Response(equipment_to_dict(item, request.user))


class EquipmentPhotosView(APIView):
    """Ajout / suppression de photos par le donateur tant que l'annonce est disponible."""
    permission_classes = [IsDonor]

    def post(self, request, item_id):
        item = services.get(item_id)
        files = extract_photos(request, existing=len(all_photos(item)))
        return Response(equipment_to_dict(services.add_photos(request.user, item_id, files), request.user))

    def delete(self, request, item_id, index):
        return Response(equipment_to_dict(services.remove_photo(request.user, item_id, index), request.user))


class InternalEquipmentView(APIView):
    authentication_classes = []
    permission_classes = [IsInternalService]
    ACTIONS = {"reserve": services.reserve, "release": services.release, "handover": services.hand_over}

    @staticmethod
    def as_internal(item) -> dict:
        return {
            "id": str(item.id),
            "type": "equipment",
            "name": item.title,
            "status": item.status,
            "available": item.status == "DISPONIBLE",
            "donor_id": str(item.donor_id),
            "governorate": item.governorate,
            "requires_prescription": False,
            "photo_url": photo_url(item.photo),
            "removed_reason": item.removed_reason,
        }

    def get(self, request, item_id):
        return Response(self.as_internal(services.get(item_id)))

    def post(self, request, item_id, action):
        if action not in self.ACTIONS:
            return Response({"detail": "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.as_internal(self.ACTIONS[action](item_id)))
