"""Authentification DRF par jeton JWT « Bearer », utilisée par tous les services."""
import uuid

import jwt
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from .roles import AccountStatus
from .tokens import ACCESS, decode_token


class TokenUser:
    """Utilisateur reconstruit à partir du jeton (aucun accès base de données)."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, payload: dict):
        self.id = uuid.UUID(payload["sub"])
        self.email = payload.get("email", "")
        self.roles = frozenset(payload.get("roles", []))
        self.status = payload.get("status")
        self.payload = payload

    @property
    def pk(self):  # utilisé par le throttling DRF
        return self.id

    @property
    def is_active(self) -> bool:
        return self.status == AccountStatus.ACTIVE

    def has_role(self, *roles: str) -> bool:
        return bool(self.roles.intersection(roles))

    def __str__(self) -> str:
        return f"{self.email} ({', '.join(sorted(self.roles))})"


class JWTAuthentication(BaseAuthentication):
    keyword = b"bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).split()
        if not header or header[0].lower() != self.keyword:
            return None
        if len(header) != 2:
            raise AuthenticationFailed("En-tête Authorization invalide.")
        try:
            payload = decode_token(header[1].decode(), ACCESS)
        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Jeton expiré.")
        except (jwt.InvalidTokenError, ValueError):
            raise AuthenticationFailed("Jeton invalide.")
        return TokenUser(payload), payload

    def authenticate_header(self, request):
        return 'Bearer realm="medshare"'
