"""Logique métier de auth-service (indépendante de HTTP)."""
import logging
import uuid
from datetime import datetime, timezone

import jwt
from cassandra.cqlengine.query import LWTException
from django.contrib.auth.hashers import check_password, make_password
from rest_framework.exceptions import AuthenticationFailed, NotFound, PermissionDenied, ValidationError

from medshare_common import tokens
from medshare_common.events import publish_event
from medshare_common.exceptions import Conflict
from medshare_common.roles import ADMIN, PHARMACIST, AccountStatus

from .models import RevokedToken, User, UserByEmail, UserByRole, utcnow

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------- création

def create_user(*, email, password, first_name, last_name, roles, status,
                governorate=None, phone=None, license_number=None, consent=True) -> User:
    """Crée un compte. L'unicité de l'e-mail est garantie par une transaction légère (LWT)."""
    user_id = uuid.uuid4()
    try:
        UserByEmail.if_not_exists().create(email=email, user_id=user_id)
    except LWTException:
        raise Conflict("Un compte existe déjà avec cet e-mail.")

    try:
        now = utcnow()
        user = User.create(
            id=user_id,
            email=email,
            password_hash=make_password(password),
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            phone=phone or None,
            governorate=governorate,
            roles=set(roles),
            status=status,
            license_number=license_number or None,
            consent_at=now if consent else None,
            created_at=now,
            updated_at=now,
        )
        for role in roles:
            _index_role(user, role)
    except Exception:
        # On libère l'e-mail pour ne pas laisser de compte « fantôme ».
        UserByEmail.objects(email=email).delete()
        raise
    return user


def register_user(data: dict) -> User:
    roles = set(data["roles"])
    # Un pharmacien n'a aucun droit tant qu'un administrateur ne l'a pas vérifié.
    status = AccountStatus.PENDING_VERIFICATION if PHARMACIST in roles else AccountStatus.ACTIVE
    user = create_user(
        email=data["email"],
        password=data["password"],
        first_name=data["first_name"],
        last_name=data["last_name"],
        roles=roles,
        status=status,
        governorate=data["governorate"],
        phone=data.get("phone"),
        license_number=data.get("license_number"),
        consent=data["consent"],
    )
    publish_event(
        "user.registered",
        actor_id=user.id, actor_roles=roles,
        resource_type="user", resource_id=user.id,
        data={"roles": sorted(roles), "status": status},
    )
    return user


def _index_role(user: User, role: str) -> None:
    UserByRole.create(
        role=role,
        user_id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        governorate=user.governorate,
        license_number=user.license_number,
        status=user.status,
        created_at=user.created_at,
    )


# ---------------------------------------------------------------- lecture

def get_user(user_id) -> User:
    user = User.objects(id=user_id).first()
    if user is None:
        raise NotFound("Utilisateur introuvable.")
    return user


def list_users(role: str | None = None, status: str | None = None) -> list[UserByRole]:
    roles = [role] if role else sorted({ADMIN, PHARMACIST, "DONOR", "BENEFICIARY"})
    seen, rows = set(), []
    for r in roles:
        for row in UserByRole.objects(role=r):
            if row.user_id in seen or (status and row.status != status):
                continue
            seen.add(row.user_id)
            rows.append(row)
    rows.sort(key=lambda row: row.created_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return rows


# ---------------------------------------------------------------- connexion / jetons

def authenticate(email: str, password: str) -> User:
    index = UserByEmail.objects(email=email).first()
    user = User.objects(id=index.user_id).first() if index else None
    if user is None:
        make_password(password)  # temps de réponse constant : ne révèle pas si l'e-mail existe
        raise AuthenticationFailed("E-mail ou mot de passe incorrect.")
    if not check_password(password, user.password_hash):
        raise AuthenticationFailed("E-mail ou mot de passe incorrect.")
    if user.status == AccountStatus.SUSPENDED:
        raise PermissionDenied("Ce compte est suspendu. Contactez l'administrateur.")
    user.update(last_login_at=utcnow())
    return user


def issue_tokens(user: User) -> dict:
    claims = dict(user_id=user.id, email=user.email, roles=user.roles or set(), status=user.status,
                  token_version=user.token_version or 0)
    access, _, access_exp = tokens.create_token(**claims, token_type=tokens.ACCESS)
    refresh, _, _ = tokens.create_token(**claims, token_type=tokens.REFRESH)
    return {"access": access, "refresh": refresh, "access_expires_at": access_exp.isoformat()}


def _decode_refresh(refresh: str) -> dict:
    try:
        payload = tokens.decode_token(refresh, tokens.REFRESH)
    except jwt.ExpiredSignatureError:
        raise AuthenticationFailed("Session expirée, veuillez vous reconnecter.")
    except jwt.InvalidTokenError:
        raise AuthenticationFailed("Jeton de rafraîchissement invalide.")
    if RevokedToken.objects(jti=payload["jti"]).first():
        raise AuthenticationFailed("Jeton de rafraîchissement révoqué.")
    return payload


def _revoke(payload: dict) -> None:
    remaining = int(payload["exp"] - datetime.now(timezone.utc).timestamp())
    RevokedToken.ttl(max(remaining, 1)).create(jti=payload["jti"], user_id=uuid.UUID(payload["sub"]))


def refresh_tokens(refresh: str) -> tuple[User, dict]:
    """Rotation : l'ancien jeton est révoqué, un nouveau couple est émis.

    Les rôles et le statut sont relus en base : c'est ainsi qu'un pharmacien
    activé par l'administrateur obtient ses droits sans se réinscrire.
    """
    payload = _decode_refresh(refresh)
    user = User.objects(id=uuid.UUID(payload["sub"])).first()
    if user is None or user.status == AccountStatus.SUSPENDED:
        raise AuthenticationFailed("Compte indisponible.")
    if payload.get("tv", 0) != (user.token_version or 0):
        raise AuthenticationFailed("Votre mot de passe a été modifié : veuillez vous reconnecter.")
    _revoke(payload)
    return user, issue_tokens(user)


def change_password(user_id, current_password: str, new_password: str) -> tuple[User, dict]:
    """Change le mot de passe après vérification de l'actuel.

    - le mot de passe est haché (PBKDF2), jamais stocké ni journalisé en clair ;
    - `token_version` est incrémenté : toutes les autres sessions (jetons de
      rafraîchissement) sont invalidées ; la session courante reçoit de nouveaux jetons.
    """
    user = get_user(user_id)
    if not check_password(current_password, user.password_hash):
        raise ValidationError({"current_password": ["Le mot de passe actuel est incorrect."]})
    if check_password(new_password, user.password_hash):
        raise ValidationError({"new_password": ["Le nouveau mot de passe doit être différent de l'actuel."]})
    now = utcnow()
    user.update(
        password_hash=make_password(new_password),
        token_version=(user.token_version or 0) + 1,
        password_changed_at=now,
        updated_at=now,
    )
    user = get_user(user_id)
    publish_event("user.password_changed", actor_id=user.id, actor_roles=user.roles or (),
                  resource_type="user", resource_id=user.id)
    logger.info("Mot de passe modifié pour le compte %s", user.id)
    return user, issue_tokens(user)


def active_user_ids(role: str) -> list[str]:
    """Identifiants des comptes ACTIFS d'un rôle (ex. pharmaciens à notifier)."""
    return [str(r.user_id) for r in UserByRole.objects(role=role) if r.status == AccountStatus.ACTIVE]


def logout(refresh: str) -> None:
    _revoke(_decode_refresh(refresh))


# ---------------------------------------------------------------- profil / administration

PROFILE_FIELDS = ("first_name", "last_name", "phone", "governorate")


def update_profile(user: User, data: dict) -> User:
    changes = {k: (v or None) for k, v in data.items() if k in PROFILE_FIELDS}
    if not changes:
        return user
    user.update(**changes, updated_at=utcnow())
    index_changes = {k: v for k, v in changes.items() if k in ("first_name", "last_name", "governorate")}
    if index_changes:
        for role in user.roles or ():
            UserByRole.objects(role=role, user_id=user.id).update(**index_changes)
    return user


def set_status(admin, user_id, new_status: str, reason: str | None) -> User:
    user = get_user(user_id)
    if user.id == admin.id:
        raise PermissionDenied("Vous ne pouvez pas modifier votre propre statut.")
    if ADMIN in (user.roles or ()):
        raise PermissionDenied("Le statut d'un administrateur ne peut pas être modifié ici.")

    previous = user.status
    if previous == new_status:
        return user

    user.update(status=new_status, status_reason=reason or None, updated_at=utcnow())
    for role in user.roles or ():
        UserByRole.objects(role=role, user_id=user.id).update(status=new_status)

    activated_pharmacist = (
        PHARMACIST in user.roles
        and previous == AccountStatus.PENDING_VERIFICATION
        and new_status == AccountStatus.ACTIVE
    )
    publish_event(
        "user.pharmacist_activated" if activated_pharmacist else "user.status_changed",
        actor_id=admin.id, actor_roles=admin.roles,
        resource_type="user", resource_id=user.id,
        data={"previous_status": previous, "new_status": new_status, "reason": reason or None},
    )
    return user
