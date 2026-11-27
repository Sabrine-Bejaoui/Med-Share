"""Consommateur RabbitMQ : transforme les événements MedShare en notifications.

Lancement : python manage.py consume_events   (processus séparé du serveur HTTP)
File durable dédiée : un arrêt de ce consommateur ne fait perdre aucune notification.
"""
import json
import logging
import time

import pika
from django.conf import settings
from django.core.management.base import BaseCommand

from medshare_common.env import env
from medshare_common.events import _connection_parameters
from notifications.services import handle_event

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Écoute l'exchange medshare.events et crée les notifications."

    def handle(self, *args, **options):
        exchange = env("RABBITMQ_EXCHANGE", "medshare.events")
        queue = settings.NOTIFICATION_QUEUE
        while True:
            try:
                conn = pika.BlockingConnection(_connection_parameters())
                channel = conn.channel()
                channel.exchange_declare(exchange=exchange, exchange_type="topic", durable=True)
                channel.queue_declare(queue=queue, durable=True)
                for key in ("medication.*", "equipment.*", "request.*", "message.*", "user.*"):
                    channel.queue_bind(queue=queue, exchange=exchange, routing_key=key)
                channel.basic_qos(prefetch_count=10)
                channel.basic_consume(queue=queue, on_message_callback=self.on_message)
                self.stdout.write(self.style.SUCCESS(f"En écoute sur {exchange} → {queue}"))
                channel.start_consuming()
            except KeyboardInterrupt:
                break
            except pika.exceptions.AMQPError:
                logger.exception("Connexion RabbitMQ perdue, nouvelle tentative dans 5 s")
                time.sleep(5)

    def on_message(self, channel, method, properties, body):
        try:
            event = json.loads(body)
            count = handle_event(event)
            logger.info("%s → %d notification(s)", event.get("type"), count)
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except (ValueError, KeyError):
            logger.exception("Message invalide, écarté")
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:  # noqa: BLE001 - service ou base indisponible : on réessaiera
            logger.exception("Échec du traitement, message remis en file")
            time.sleep(2)
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
