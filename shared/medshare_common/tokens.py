"""Création et vérification des jetons JWT.

Seul auth-service crée des jetons ; tous les services les vérifient localement
avec le secret partagé JWT_SECRET (HS256).
"""
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from .env import env, env_bool, env_int

ALGORITHM = "HS256"
ISSUER = "medshare-auth"
ACCESS = "access"
REFRESH = "refresh"


def _secret() -> str:
    secret = env("JWT_SECRET", required=True)
    if secret == "change-me" and not env_bool("DJANGO_DEBUG"):
        raise RuntimeError("JWT_SECRET doit être changé hors mode développement.")
    return secret


def access_lifetime() -> timedelta:
    return timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 30))


def refresh_lifetime() -> timedelta:
    return timedelta(days=env_int("JWT_REFRESH_DAYS", 7))


def create_token(*, user_id, email: str, roles, status: str, token_type: str,
                 token_version: int = 0) -> tuple[str, str, datetime]:
    """Retourne (jeton, jti, date d'expiration).

    `token_version` (« tv ») est incrémenté à chaque changement de mot de passe :
    les jetons de rafraîchissement émis avant deviennent inutilisables.
    """
    now = datetime.now(timezone.utc)
    expires = now + (access_lifetime() if token_type == ACCESS else refresh_lifetime())
    jti = uuid.uuid4().hex
    payload = {
        "iss": ISSUER,
        "sub": str(user_id),
        "email": email,
        "roles": sorted(roles),
        "status": status,
        "type": token_type,
        "jti": jti,
        "tv": int(token_version or 0),
        "iat": now,
        "exp": expires,
    }
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM), jti, expires


def decode_token(token: str, expected_type: str) -> dict:
    """Décode et vérifie un jeton. Lève jwt.InvalidTokenError si invalide."""
    payload = jwt.decode(
        token,
        _secret(),
        algorithms=[ALGORITHM],
        issuer=ISSUER,
        options={"require": ["exp", "iat", "sub", "type", "jti"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Type de jeton inattendu.")
    return payload
