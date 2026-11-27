"""Modèles Cassandra (cqlengine) du keyspace medshare_auth.

Cassandra se modélise « par requête » : une table par façon de lire les données.
  - users           : lecture d'un compte par son id
  - users_by_email  : connexion par e-mail + unicité de l'e-mail (transaction légère LWT)
  - users_by_role   : liste des comptes d'un rôle pour l'administrateur
  - revoked_tokens  : jetons de rafraîchissement révoqués (déconnexion), avec TTL
"""
import uuid
from datetime import datetime, timezone

from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model


def utcnow():
    return datetime.now(timezone.utc)


class User(Model):
    __table_name__ = "users"

    id = columns.UUID(primary_key=True, default=uuid.uuid4)
    email = columns.Text(required=True)
    password_hash = columns.Text(required=True)
    first_name = columns.Text(required=True)
    last_name = columns.Text(required=True)
    phone = columns.Text()
    governorate = columns.Text()
    roles = columns.Set(columns.Text)
    status = columns.Text(required=True)
    # Numéro d'inscription au tableau de l'Ordre des pharmaciens (pharmaciens uniquement)
    license_number = columns.Text()
    status_reason = columns.Text()
    consent_at = columns.DateTime()
    last_login_at = columns.DateTime()
    # Incrémenté à chaque changement de mot de passe (invalide les sessions existantes)
    token_version = columns.Integer(default=0)
    password_changed_at = columns.DateTime()
    created_at = columns.DateTime(default=utcnow)
    updated_at = columns.DateTime(default=utcnow)


class UserByEmail(Model):
    __table_name__ = "users_by_email"

    email = columns.Text(primary_key=True)
    user_id = columns.UUID(required=True)


class UserByRole(Model):
    __table_name__ = "users_by_role"

    role = columns.Text(partition_key=True)
    user_id = columns.UUID(primary_key=True)
    email = columns.Text()
    first_name = columns.Text()
    last_name = columns.Text()
    governorate = columns.Text()
    license_number = columns.Text()
    status = columns.Text()
    created_at = columns.DateTime()


class RevokedToken(Model):
    __table_name__ = "revoked_tokens"

    jti = columns.Text(primary_key=True)
    user_id = columns.UUID()
    revoked_at = columns.DateTime(default=utcnow)


ALL_MODELS = [User, UserByEmail, UserByRole, RevokedToken]
