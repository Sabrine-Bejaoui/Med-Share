from django.core.management.base import BaseCommand

from medshare_common.cassandra_db import sync_models
from notifications.models import ALL_MODELS


class Command(BaseCommand):
    help = "Crée ou met à jour les tables Cassandra du keyspace medshare_notifications."

    def handle(self, *args, **options):
        sync_models(ALL_MODELS)
        self.stdout.write(self.style.SUCCESS(
            "Tables prêtes : " + ", ".join(m.__table_name__ for m in ALL_MODELS)))
