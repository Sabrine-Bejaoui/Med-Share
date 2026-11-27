from django.apps import AppConfig
from django.conf import settings


class HistoryConfig(AppConfig):
    name = "history"
    verbose_name = "Historique des opérations"

    def ready(self):
        from medshare_common.cassandra_db import setup_for_django

        setup_for_django(settings.CASSANDRA_KEYSPACE)
