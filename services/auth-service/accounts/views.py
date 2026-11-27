from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from medshare_common.internal import IsInternalService
from medshare_common.permissions import IsAdmin
from medshare_common.roles import ALL_ROLES, AccountStatus
from medshare_common.views import make_health_view

from . import services
from .serializers import (
    LoginSerializer, PasswordChangeSerializer, ProfileSerializer, RefreshSerializer, RegisterSerializer,
    StatusUpdateSerializer, UserFilterSerializer, role_row_to_dict, user_to_dict,
)


class PublicView(APIView):
    """Point d'accès public, limité en débit (protection contre la force brute)."""
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def get_authenticate_header(self, request):
        # Sans classe d'authentification, DRF convertirait les 401 en 403.
        return 'Bearer realm="medshare"'


HealthView = make_health_view("auth-service")


class RegisterView(PublicView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.register_user(serializer.validated_data)
        message = (
            "Compte créé. Il sera activé après vérification de votre inscription à l'Ordre par un administrateur."
            if user.status == AccountStatus.PENDING_VERIFICATION
            else "Compte créé. Vous pouvez vous connecter."
        )
        return Response({"message": message, "user": user_to_dict(user)}, status=status.HTTP_201_CREATED)


class LoginView(PublicView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.authenticate(**serializer.validated_data)
        return Response({**services.issue_tokens(user), "user": user_to_dict(user)})


class RefreshView(PublicView):
    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = services.refresh_tokens(serializer.validated_data["refresh"])
        return Response({**tokens, "user": user_to_dict(user)})


class LogoutView(PublicView):
    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.logout(serializer.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    # Accessible même à un pharmacien en attente : il doit pouvoir voir son statut.
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(user_to_dict(services.get_user(request.user.id)))

    def patch(self, request):
        serializer = ProfileSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = services.update_profile(services.get_user(request.user.id), serializer.validated_data)
        return Response(user_to_dict(user))


class PasswordChangeView(APIView):
    """Changement de mot de passe (tous les rôles). Limité en débit comme la connexion."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = services.change_password(
            request.user.id,
            serializer.validated_data["current_password"],
            serializer.validated_data["new_password"],
        )
        return Response({
            "message": "Mot de passe modifié. Vos autres sessions ont été déconnectées.",
            **tokens,
            "user": user_to_dict(user),
        })


class InternalUsersView(APIView):
    """Identifiants des comptes actifs d'un rôle (notification-service)."""
    authentication_classes = []
    permission_classes = [IsInternalService]

    def get(self, request):
        role = request.query_params.get("role", "")
        if role not in ALL_ROLES:
            return Response({"detail": "Rôle inconnu."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"role": role, "ids": services.active_user_ids(role)})


class UserListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        filters = UserFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = services.list_users(**filters.validated_data)
        return Response({"count": len(rows), "results": [role_row_to_dict(r) for r in rows]})


class InternalContactView(APIView):
    """Coordonnées d'un compte, pour request-service uniquement (clé interne).

    Elles ne sont communiquées au donateur et au bénéficiaire qu'après
    approbation d'une demande, pour qu'ils organisent la remise.
    """
    authentication_classes = []
    permission_classes = [IsInternalService]

    def get(self, request, user_id):
        user = services.get_user(user_id)
        return Response({
            "id": str(user.id),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone": user.phone,
            "governorate": user.governorate,
        })


class UserStatusView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, user_id):
        serializer = StatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.set_status(
            request.user, user_id,
            serializer.validated_data["status"], serializer.validated_data.get("reason"),
        )
        return Response(user_to_dict(user))
