"""Tests unitaires (sans Cassandra) : python manage.py test donation_requests"""
import uuid
from types import SimpleNamespace

from django.test import SimpleTestCase

from medshare_common.authentication import TokenUser

from .models import Status
from .services import can_decide, can_view, messaging_state


def user(roles, status="ACTIVE", uid=None):
    return TokenUser({"sub": str(uid or uuid.uuid4()), "roles": roles, "status": status})


def req(resource_type, donor_id, beneficiary_id=None):
    return SimpleNamespace(resource_type=resource_type, donor_id=donor_id,
                           beneficiary_id=beneficiary_id or uuid.uuid4(), status=Status.EN_ATTENTE)


class DecisionRightsTests(SimpleTestCase):
    """Après la vérification de l'article, la demande appartient au donateur et au bénéficiaire."""

    def setUp(self):
        self.donor_id = uuid.uuid4()
        self.donor = user(["DONOR", "BENEFICIARY"], uid=self.donor_id)
        self.pharmacist = user(["PHARMACIST"])
        self.admin = user(["ADMIN"])

    def test_donor_decides_for_medication_and_equipment(self):
        for rtype in ("medication", "equipment"):
            self.assertTrue(can_decide(self.donor, req(rtype, self.donor_id)))

    def test_pharmacist_no_longer_decides_requests(self):
        for rtype in ("medication", "equipment"):
            self.assertFalse(can_decide(self.pharmacist, req(rtype, self.donor_id)))

    def test_other_donor_cannot_decide(self):
        self.assertFalse(can_decide(self.donor, req("medication", uuid.uuid4())))

    def test_suspended_donor_cannot_decide(self):
        self.assertFalse(can_decide(user(["DONOR"], "SUSPENDED", uid=self.donor_id), req("equipment", self.donor_id)))

    def test_chat_open_from_request_for_both_types_and_closed_after(self):
        for rtype in ("medication", "equipment"):
            r = req(rtype, self.donor_id)
            self.assertTrue(messaging_state(r)[0])
            r.status = Status.APPROUVEE
            self.assertTrue(messaging_state(r)[0])
            for closed in (Status.REFUSEE, Status.ANNULEE, Status.REMISE_CONFIRMEE):
                r.status = closed
                self.assertFalse(messaging_state(r)[0])

    def test_complete_updates_request_before_resource(self):
        """La demande passe d'abord à REMISE_CONFIRMEE (LWT), puis l'article est marqué remis."""
        from unittest import mock
        from . import services
        r = req("equipment", self.donor_id)
        r.status, r.id, r.resource_id = Status.APPROUVEE, uuid.uuid4(), uuid.uuid4()
        calls = []
        with mock.patch.object(services, "get", return_value=r), \
             mock.patch.object(services, "_transition", side_effect=lambda q, frm, to, **kw: calls.append(("transition", to)) or q), \
             mock.patch.object(services, "resource", side_effect=lambda *a: calls.append(("resource", a[2]))), \
             mock.patch.object(services, "_publish") as pub:
            services.complete(self.donor, r.id)
        self.assertEqual(calls, [("transition", Status.REMISE_CONFIRMEE), ("resource", "handover")])
        pub.assert_called_once()

    def test_complete_compensates_when_handover_fails(self):
        """Si l'article ne peut pas être marqué remis, la demande revient à APPROUVEE et l'erreur remonte."""
        from unittest import mock
        from . import services
        from medshare_common.internal import ServiceUnavailable
        r = req("medication", self.donor_id)
        r.status, r.id, r.resource_id = Status.APPROUVEE, uuid.uuid4(), uuid.uuid4()
        transitions = []
        with mock.patch.object(services, "get", return_value=r), \
             mock.patch.object(services, "_transition", side_effect=lambda q, frm, to, **kw: transitions.append((set(frm), to)) or q), \
             mock.patch.object(services, "resource", side_effect=ServiceUnavailable()), \
             mock.patch.object(services, "_publish") as pub:
            with self.assertRaises(ServiceUnavailable):
                services.complete(self.donor, r.id)
        self.assertEqual(transitions, [({Status.APPROUVEE}, Status.REMISE_CONFIRMEE),
                                       ({Status.REMISE_CONFIRMEE}, Status.APPROUVEE)])
        pub.assert_not_called()

    def test_visibility(self):
        stranger = user(["BENEFICIARY"])
        r = req("medication", self.donor_id)
        self.assertTrue(can_view(self.donor, r))
        self.assertFalse(can_view(stranger, r))
        self.assertFalse(can_view(self.pharmacist, r))
        self.assertTrue(can_view(self.admin, r))
