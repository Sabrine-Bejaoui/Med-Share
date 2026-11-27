"""Appels REST entre microservices (routes /internal/...).

Les routes internes sont protégées par une clé partagée (en-tête X-Internal-Key).
En production, elles ne doivent pas être exposées par la passerelle.
"""
import hmac
import json
import logging
import urllib.error
import urllib.request

from rest_framework.exceptions import APIException
from rest_framework.permissions import BasePermission

from .env import env

logger = logging.getLogger(__name__)
HEADER = "X-Internal-Key"


def _key() -> str:
    return env("INTERNAL_API_KEY", required=True)


class IsInternalService(BasePermission):
    message = "Route réservée aux services internes."

    def has_permission(self, request, view):
        provided = request.headers.get(HEADER, "")
        return bool(provided) and hmac.compare_digest(provided, _key())


class ServiceUnavailable(APIException):
    status_code = 503
    default_detail = "Un service interne est indisponible, réessayez plus tard."
    default_code = "service_unavailable"


class InternalError(Exception):
    def __init__(self, status: int, body: dict):
        super().__init__(f"HTTP {status}: {body}")
        self.status = status
        self.body = body

    @property
    def detail(self) -> str:
        return self.body.get("detail") if isinstance(self.body, dict) else str(self.body)


def call(service_env: str, path: str, method: str = "GET", payload: dict | None = None) -> dict:
    """Appelle un autre service. Lève InternalError (4xx) ou ServiceUnavailable."""
    base = env(service_env, required=True).rstrip("/")
    data = json.dumps(payload or {}).encode() if method != "GET" else None
    req = urllib.request.Request(
        f"{base}{path}", data=data, method=method,
        headers={HEADER: _key(), "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read() or b"{}")
        except ValueError:
            body = {}
        if exc.code >= 500:
            logger.error("Erreur %s sur %s%s", exc.code, base, path)
            raise ServiceUnavailable()
        raise InternalError(exc.code, body)
    except (urllib.error.URLError, TimeoutError):
        logger.exception("Service injoignable : %s%s", base, path)
        raise ServiceUnavailable()
