"""Tests unitaires (sans Cassandra) : python manage.py test history"""
import uuid
from datetime import datetime, timezone

from django.test import SimpleTestCase

from medshare_common.authentication import TokenUser

from .services import local_day, visible_for


class HistoryTests(SimpleTestCase):
    def test_local_day_uses_tunis_time(self):
        # 23h30 UTC le 31/12 = 00h30 le 01/01 à Tunis (UTC+1)
        self.assertEqual(local_day(datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc)), "2027-01-01")

    def test_pharmacist_sees_only_medication_circuit(self):
        items = [
            {"resource_type": "medication", "data": {}},
            {"resource_type": "request", "data": {"resource_type": "medication"}},
            {"resource_type": "request", "data": {"resource_type": "equipment"}},
            {"resource_type": "user", "data": {}},
        ]
        pharmacist = TokenUser({"sub": str(uuid.uuid4()), "roles": ["PHARMACIST"], "status": "ACTIVE"})
        admin = TokenUser({"sub": str(uuid.uuid4()), "roles": ["ADMIN"], "status": "ACTIVE"})
        self.assertEqual(len(visible_for(pharmacist, items)), 1)  # vérification uniquement
        self.assertEqual(len(visible_for(admin, items)), 4)
