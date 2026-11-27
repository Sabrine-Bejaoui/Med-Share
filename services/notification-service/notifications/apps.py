from django.apps import AppConfig
from django.conf import settings


class NotificationsConfig(AppConfig):
    name = "notifications"
    verbose_name = "Notifications"

    def ready(self):
        from medshare_common.cassandra_db import setup_for_django

        setup_for_django(settings.CASSANDRA_KEYSPACE)
