"""Publication d'événements métier sur RabbitMQ (exchange topic `medshare.events`).

Règle : un événement ne contient JAMAIS de donnée de santé ni de donnée personnelle
superflue (pas d'e-mail, pas de téléphone, pas d'ordonnance) — seulement des identifiants
et des changements de statut.
"""
import json
import logging
import uuid
from datetime import datetime, timezone

import pika

from .env import env, env_int

logger = logging.getLogger(__name__)


def build_event(event_type: str, *, actor_id=None, actor_roles=(), resource_type: str,
                resource_id, data: dict | None = None) -> dict:
    return {
        "event_id": str(uuid.uuid4()),
        "type": event_type,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "actor": {
            "id": str(actor_id) if actor_id else None,
            "roles": sorted(actor_roles),
        },
        "resource": {"type": resource_type, "id": str(resource_id)},
        "data": data or {},
    }


def _connection_parameters() -> pika.ConnectionParameters:
    return pika.ConnectionParameters(
        host=env("RABBITMQ_HOST", "localhost"),
        port=env_int("RABBITMQ_PORT", 5672),
        credentials=pika.PlainCredentials(
            env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest")
        ),
        connection_attempts=2,
        retry_delay=1,
        socket_timeout=5,
        blocked_connection_timeout=5,
    )


def publish_event(event_type: str, **kwargs) -> bool:
    """Publie un événement. Retourne False (et journalise) si RabbitMQ est indisponible.

    L'opération métier n'est pas annulée si la publication échoue ; une étape
    ultérieure pourra ajouter un « outbox » pour garantir la livraison.
    """
    event = build_event(event_type, **kwargs)
    exchange = env("RABBITMQ_EXCHANGE", "medshare.events")
    try:
        with pika.BlockingConnection(_connection_parameters()) as connection:
            channel = connection.channel()
            channel.exchange_declare(exchange=exchange, exchange_type="topic", durable=True)
            channel.basic_publish(
                exchange=exchange,
                routing_key=event_type,
                body=json.dumps(event).encode("utf-8"),
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=pika.DeliveryMode.Persistent,
                    message_id=event["event_id"],
                ),
            )
        logger.info("Événement publié : %s (%s)", event_type, event["event_id"])
        return True
    except Exception:  # noqa: BLE001 - on ne veut jamais casser la requête HTTP
        logger.exception("Échec de publication de l'événement %s", event_type)
        return False
