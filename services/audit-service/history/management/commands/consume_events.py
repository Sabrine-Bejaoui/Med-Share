"""Consommateur RabbitMQ : enregistre TOUS les événements MedShare dans l'historique.

Lancement : python manage.py consume_events   (processus séparé du serveur HTTP)

La file est durable et les messages persistants : si ce consommateur est arrêté,
les événements attendent dans RabbitMQ et sont enregistrés au redémarrage.
"""
import json
import logging
import time

import pika
from django.conf import settings
from django.core.management.base import BaseCommand

from history.services import store
from medshare_common.env import env
from medshare_common.events import _connection_parameters

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Écoute l'exchange medshare.events et enregistre l'historique."

    def handle(self, *args, **options):
        exchange = env("RABBITMQ_EXCHANGE", "medshare.events")
        queue = settings.AUDIT_QUEUE
        while True:
            try:
                connection = pika.BlockingConnection(_connection_parameters())
                channel = connection.channel()
                channel.exchange_declare(exchange=exchange, exchange_type="topic", durable=True)
                channel.queue_declare(queue=queue, durable=True)
                channel.queue_bind(queue=queue, exchange=exchange, routing_key="#")
                channel.basic_qos(prefetch_count=20)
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
            created = store(event)
            logger.info("%s %s", "Enregistré" if created else "Doublon ignoré", event.get("type"))
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except (ValueError, KeyError):
            logger.exception("Message invalide, écarté : %r", body[:200])
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:  # noqa: BLE001 - Cassandra indisponible : on réessaiera
            logger.exception("Échec d'enregistrement, message remis en file")
            time.sleep(2)
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
