"""Tests unitaires (sans Cassandra ni réseau) : python manage.py test notifications"""
from unittest import mock

from django.test import SimpleTestCase

from . import rules

DONOR, BENEF, PH1, PH2 = "d0", "b0", "p1", "p2"
REQ = {"resource_type": "equipment", "resource_name": "Fauteuil", "donor_id": DONOR, "beneficiary_id": BENEF,
       "decision_reason": "Déjà donné"}


def event(type_, rid="r1", actor=None, data=None):
    return {"event_id": "e", "type": type_, "resource": {"id": rid}, "actor": {"id": actor}, "data": data or {}}


@mock.patch.object(rules, "active_ids", return_value=[PH1, PH2])
@mock.patch.object(rules, "medication", return_value={"name": "Doliprane", "donor_id": DONOR, "rejection_reason": "Photo floue"})
@mock.patch.object(rules, "request_info", return_value=REQ)
class RuleTests(SimpleTestCase):
    def recipients(self, ev):
        return sorted(n["user_id"] for n in rules.build(ev))

    def test_new_medication_notifies_all_active_pharmacists(self, *_):
        self.assertEqual(self.recipients(event("medication.submitted")), [PH1, PH2])

    def test_validation_and_rejection_notify_donor(self, *_):
        self.assertEqual(self.recipients(event("medication.validated")), [DONOR])
        notes = rules.build(event("medication.rejected"))
        self.assertEqual(notes[0]["user_id"], DONOR)
        self.assertIn("Photo floue", notes[0]["body"])

    def test_new_request_notifies_donor(self, *_):
        self.assertEqual(self.recipients(event("request.created")), [DONOR])

    def test_pharmacist_never_notified_about_requests(self, _req, _med, _ids):
        with mock.patch.object(rules, "request_info", return_value={**REQ, "resource_type": "medication"}):
            for t in ("request.created", "request.approved", "request.rejected", "request.completed"):
                recipients = {n["user_id"] for n in rules.build(event(t, actor=DONOR))}
                self.assertFalse(recipients & {PH1, PH2}, t)

    def test_message_notifies_only_recipient_without_content(self, *_):
        notes = rules.build(event("message.sent", data={"recipient_id": BENEF}))
        self.assertEqual([n["user_id"] for n in notes], [BENEF])
        self.assertNotIn("Bonjour", notes[0]["body"])

    def test_completion_notifies_the_other_party(self, *_):
        self.assertEqual(self.recipients(event("request.completed", actor=DONOR)), [BENEF])
        self.assertEqual(self.recipients(event("request.completed", actor=BENEF)), [DONOR])

    def test_status_updates_reach_beneficiary(self, *_):
        self.assertEqual(self.recipients(event("request.approved")), [BENEF])
        self.assertEqual(self.recipients(event("request.rejected")), [BENEF])
