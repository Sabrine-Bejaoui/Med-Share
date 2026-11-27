import uuid

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from medshare_common.internal import IsInternalService
from medshare_common.permissions import IsActiveUser, IsAdmin, IsBeneficiary, IsDonor
from medshare_common.views import make_health_view

from . import services
from .models import Status
from .serializers import (
    CreateSerializer, DecisionSerializer, MessageSerializer, QueueFilterSerializer, RejectSerializer,
    conversation_to_dict, message_to_dict, request_to_dict,
)

HealthView = make_health_view("request-service")

HANDOVER_NOTICE = (
    "Organisez la remise directement entre vous, dans un lieu public si possible. "
    "Le don est gratuit : ne versez et n'acceptez jamais d'argent."
)


def _list(rows, viewer):
    return Response({"count": len(rows), "results": [request_to_dict(r, viewer) for r in rows]})


class RequestCreateView(APIView):
    permission_classes = [IsBeneficiary]

    def post(self, request):
        serializer = CreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req, created = services.create(request.user, serializer.validated_data)
        if not created:
            return Response(
                {"message": "Vous avez déjà une demande en cours pour cet article : voici votre conversation.",
                 "existing": True, "request": request_to_dict(req, request.user)},
                status=status.HTTP_200_OK,
            )
        # Le pharmacien a déjà vérifié l'article : c'est le donateur qui accepte ou refuse
        # la demande, pour les médicaments comme pour les équipements (voir services.can_decide).
        return Response(
            {"message": "Demande envoyée au donateur. Échangez avec lui dans la conversation ; "
                        "il acceptera ou refusera votre demande.",
             "existing": False, "request": request_to_dict(req, request.user)},
            status=status.HTTP_201_CREATED,
        )


class ConversationListView(APIView):
    """Conversations de l'utilisateur (en tant que donateur et/ou bénéficiaire)."""
    permission_classes = [IsActiveUser]

    def get(self, request):
        items = services.conversations_of(request.user)
        return Response({"count": len(items), "results": [conversation_to_dict(i, request.user) for i in items]})


class UnreadCountView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request):
        return Response({"unread": services.unread_total(request.user)})


class MessagesView(APIView):
    """GET : messages (paramètre ?after=<id> pour ne récupérer que les nouveaux). POST : envoyer."""
    permission_classes = [IsActiveUser]

    def get(self, request, request_id):
        after = request.query_params.get("after")
        try:
            after = uuid.UUID(after) if after else None
        except ValueError:
            after = None
        req, messages, other_read = services.read_messages(request.user, request_id, after)
        return Response({
            "conversation": request_to_dict(req, request.user),
            "other_last_read_at": other_read.isoformat() if other_read else None,
            "results": [message_to_dict(m, req, request.user, other_read) for m in messages],
        })

    def post(self, request, request_id):
        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = services.send_message(request.user, request_id, serializer.validated_data["body"])
        req = services.get_conversation(request.user, request_id)
        return Response(message_to_dict(msg, req, request.user, None), status=status.HTTP_201_CREATED)


class InternalRequestView(APIView):
    """Informations d'une demande pour notification-service (clé interne)."""
    authentication_classes = []
    permission_classes = [IsInternalService]

    def get(self, request, request_id):
        req = services.get(request_id)
        return Response({
            "id": str(req.id),
            "resource_type": req.resource_type,
            "resource_id": str(req.resource_id),
            "resource_name": req.resource_name,
            "donor_id": str(req.donor_id),
            "beneficiary_id": str(req.beneficiary_id),
            "status": req.status,
            "decision_reason": req.decision_reason,
        })


class MyRequestsView(APIView):
    permission_classes = [IsBeneficiary]

    def get(self, request):
        return _list(services.of_beneficiary(request.user.id), request.user)


class IncomingRequestsView(APIView):
    """Demandes reçues sur mes dons : le donateur accepte ou refuse (médicaments et équipements)."""
    permission_classes = [IsDonor]

    def get(self, request):
        return _list(services.of_donor(request.user.id), request.user)


class AdminListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        filters = QueueFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        return _list(services.queue(**filters.validated_data), request.user)


class RequestDetailView(APIView):
    permission_classes = [IsActiveUser]

    def get(self, request, request_id):
        req = services.get_visible(request.user, request_id)
        contacts = None
        parties = (req.donor_id, req.beneficiary_id)
        if req.status in (Status.APPROUVEE, Status.REMISE_CONFIRMEE) and request.user.id in parties:
            other = req.beneficiary_id if request.user.id == req.donor_id else req.donor_id
            contacts = {"other_party": services.contact(other), "notice": HANDOVER_NOTICE}
        return Response(request_to_dict(req, request.user, contacts))


class ApproveView(APIView):
    permission_classes = [IsActiveUser]

    def post(self, request, request_id):
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = services.approve(request.user, request_id, serializer.validated_data.get("reason"))
        return Response(request_to_dict(req, request.user))


class RejectView(APIView):
    permission_classes = [IsActiveUser]

    def post(self, request, request_id):
        serializer = RejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = services.reject(request.user, request_id, serializer.validated_data["reason"])
        return Response(request_to_dict(req, request.user))


class CancelView(APIView):
    permission_classes = [IsActiveUser]

    def post(self, request, request_id):
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = services.cancel(request.user, request_id, serializer.validated_data.get("reason"))
        return Response(request_to_dict(req, request.user))


class CompleteView(APIView):
    permission_classes = [IsActiveUser]

    def post(self, request, request_id):
        return Response(request_to_dict(services.complete(request.user, request_id), request.user))
