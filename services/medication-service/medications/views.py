from datetime import date

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from medshare_common.internal import IsInternalService
from medshare_common.photos import all_photos, extract_photos, photo_url
from medshare_common.permissions import HasRole, IsActiveUser, IsDonor, IsPharmacist
from medshare_common.roles import ADMIN, BENEFICIARY, PHARMACIST
from medshare_common.tunisia import GOVERNORATES
from medshare_common.views import make_health_view

from . import services
from .constants import FORMS, REJECTION_REASONS, VALIDATION_CHECKLIST
from .serializers import (
    CatalogFilterSerializer, MedicationSubmitSerializer, RejectSerializer, ValidateSerializer,
    medication_to_dict, min_expiry_date, summary_to_dict,
)

HealthView = make_health_view("medication-service")
CanBrowseCatalog = HasRole(BENEFICIARY, PHARMACIST, ADMIN)


class MetaView(APIView):
    """Référentiels pour les formulaires du frontend."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({
            "forms": [{"code": k, "label": v} for k, v in FORMS.items()],
            "rejection_reasons": [{"code": k, "label": v} for k, v in REJECTION_REASONS.items()],
            "validation_checklist": [{"code": k, "label": v} for k, v in VALIDATION_CHECKLIST.items()],
            "governorates": list(GOVERNORATES),
            "min_shelf_life_days": settings.MEDICATION_MIN_SHELF_LIFE_DAYS,
            "min_expiry_date": min_expiry_date().isoformat(),
            "today": date.today().isoformat(),
        })


class MedicationListCreateView(APIView):
    """GET : catalogue des médicaments validés. POST : dépôt par un donateur."""

    def get_permissions(self):
        return [IsDonor()] if self.request.method == "POST" else [CanBrowseCatalog()]

    def get(self, request):
        filters = CatalogFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = services.catalog(**filters.validated_data)
        results = [summary_to_dict(r, request) for r in rows]
        for item in results:
            item.pop("status", None)
        return Response({"count": len(results), "results": results})

    def post(self, request):
        serializer = MedicationSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        files = extract_photos(request)
        med = services.submit(request.user, dict(serializer.validated_data), files)
        return Response(
            {
                "message": "Médicament déposé. Il sera visible après vérification par un pharmacien.",
                "medication": medication_to_dict(med, request, request.user),
            },
            status=status.HTTP_201_CREATED,
        )


class MyDonationsView(APIView):
    permission_classes = [IsDonor]

    def get(self, request):
        rows = services.donations_of(request.user.id)
        return Response({"count": len(rows), "results": [summary_to_dict(r, request) for r in rows]})


class ReviewQueueView(APIView):
    permission_classes = [IsPharmacist]

    def get(self, request):
        rows = services.review_queue()
        return Response({
            "count": len(rows),
            "notice": "Les alertes sont des aides à la vérification : la décision appartient au pharmacien.",
            "results": [summary_to_dict(r, request, with_alerts=True) for r in rows],
        })


class MedicationDetailView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, med_id):
        med = services.get_visible(med_id, request.user)
        donor = None
        if request.user.has_role(PHARMACIST, ADMIN):
            # Informations du donateur pour l'examen pharmaceutique (jamais montrées aux bénéficiaires)
            donor = services.donor_contact(med.donor_id)
        return Response(medication_to_dict(med, request, request.user, donor))


class ValidateView(APIView):
    permission_classes = [IsPharmacist]

    def post(self, request, med_id):
        serializer = ValidateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        med = services.validate(request.user, med_id, serializer.validated_data)
        return Response(medication_to_dict(med, request, request.user))


class RejectView(APIView):
    permission_classes = [IsPharmacist]

    def post(self, request, med_id):
        serializer = RejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        med = services.reject(
            request.user, med_id,
            serializer.validated_data["reason_code"], serializer.validated_data.get("comment"),
        )
        return Response(medication_to_dict(med, request, request.user))


class MedicationPhotosView(APIView):
    """Ajout (POST, champ « photos ») ou suppression (DELETE …/photos/<index>/) par le donateur,
    uniquement tant que le médicament est en vérification."""
    permission_classes = [IsDonor]

    def post(self, request, med_id):
        med = services.get(med_id)
        files = extract_photos(request, existing=len(all_photos(med)))
        med = services.add_photos(request.user, med_id, files)
        return Response(medication_to_dict(med, request, request.user))

    def delete(self, request, med_id, index):
        med = services.remove_photo(request.user, med_id, index)
        return Response(medication_to_dict(med, request, request.user))


class InternalMedicationView(APIView):
    """Routes appelées uniquement par request-service (clé interne)."""
    authentication_classes = []
    permission_classes = [IsInternalService]
    ACTIONS = {"reserve": services.reserve, "release": services.release, "handover": services.hand_over}

    @staticmethod
    def as_internal(med) -> dict:
        return {
            "id": str(med.id),
            "type": "medication",
            "name": f"{med.name} {med.dosage}",
            "status": med.status,
            "available": med.status == "VALIDE",
            "donor_id": str(med.donor_id),
            "governorate": med.governorate,
            "requires_prescription": bool(med.requires_prescription),
            "photo_url": photo_url(med.photo),
            "rejection_reason": med.rejection_reason,
        }

    def get(self, request, med_id):
        return Response(self.as_internal(services.get(med_id)))

    def post(self, request, med_id, action):
        if action not in self.ACTIONS:
            return Response({"detail": "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.as_internal(self.ACTIONS[action](med_id)))


class WithdrawView(APIView):
    permission_classes = [IsDonor]

    def post(self, request, med_id):
        med = services.withdraw(request.user, med_id)
        return Response(medication_to_dict(med, request, request.user))
