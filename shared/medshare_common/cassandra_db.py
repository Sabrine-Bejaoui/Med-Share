"""Connexion Cassandra (cqlengine) partagée par les services.

Chaque service se connecte à SON keyspace et ne lit jamais celui d'un autre.
"""
import logging
import os
import sys
from datetime import datetime, timezone

from cassandra.cqlengine import connection
from cassandra.cqlengine.management import sync_table
from cassandra.policies import DCAwareRoundRobinPolicy

from .env import env, env_int, env_list

logger = logging.getLogger(__name__)
_connected_keyspace: str | None = None


def setup_cassandra(keyspace: str) -> None:
    """Initialise la connexion cqlengine par défaut (idempotent)."""
    global _connected_keyspace
    if _connected_keyspace == keyspace:
        return
    hosts = env_list("CASSANDRA_HOSTS", "localhost")
    connection.setup(
        hosts,
        keyspace,
        protocol_version=4,
        port=env_int("CASSANDRA_PORT", 9042),
        load_balancing_policy=DCAwareRoundRobinPolicy(local_dc=env("CASSANDRA_DC", "datacenter1")),
        retry_connect=True,
    )
    _connected_keyspace = keyspace
    logger.info("Connecté à Cassandra %s, keyspace %s", hosts, keyspace)


def setup_for_django(keyspace: str) -> None:
    """À appeler dans AppConfig.ready(). Ignoré pour les tests unitaires (sans Cassandra)."""
    if "test" in sys.argv or os.environ.get("MEDSHARE_SKIP_CASSANDRA") == "1":
        return
    setup_cassandra(keyspace)


def utcnow_ms() -> datetime:
    """Heure UTC tronquée à la milliseconde (précision des timestamps Cassandra).

    Indispensable quand un timestamp sert de clé de clustering : la valeur
    relue doit être identique à celle écrite pour pouvoir supprimer la ligne.
    """
    now = datetime.now(timezone.utc)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def sync_models(models) -> None:
    """Crée ou met à jour les tables des modèles (commande d'initialisation uniquement)."""
    os.environ.setdefault("CQLENG_ALLOW_SCHEMA_MANAGEMENT", "1")
    for model in models:
        sync_table(model)
        logger.info("Table synchronisée : %s", model.column_family_name())


def ping() -> bool:
    """Vérifie que Cassandra répond (pour /health)."""
    try:
        connection.get_session().execute("SELECT release_version FROM system.local")
        return True
    except Exception:  # noqa: BLE001
        logger.exception("Cassandra ne répond pas")
        return False
