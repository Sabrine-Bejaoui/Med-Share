from django.apps import AppConfig
from django.conf import settings


class DonationRequestsConfig(AppConfig):
    name = "donation_requests"
    verbose_name = "Demandes de dons"

    def ready(self):
        from medshare_common.cassandra_db import setup_for_django

        setup_for_django(settings.CASSANDRA_KEYSPACE)
