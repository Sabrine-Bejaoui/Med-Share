from django.core.management.base import BaseCommand

from equipment.models import ALL_MODELS
from medshare_common.cassandra_db import sync_models


class Command(BaseCommand):
    help = "Crée ou met à jour les tables Cassandra du keyspace medshare_equipment."

    def handle(self, *args, **options):
        sync_models(ALL_MODELS)
        self.stdout.write(self.style.SUCCESS(
            "Tables prêtes : " + ", ".join(m.__table_name__ for m in ALL_MODELS)))
