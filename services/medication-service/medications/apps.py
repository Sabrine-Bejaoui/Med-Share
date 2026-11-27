from django.apps import AppConfig
from django.conf import settings


class MedicationsConfig(AppConfig):
    name = "medications"
    verbose_name = "Médicaments"

    def ready(self):
        from medshare_common.cassandra_db import setup_for_django

        setup_for_django(settings.CASSANDRA_KEYSPACE)
