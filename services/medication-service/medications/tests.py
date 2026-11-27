"""Tests unitaires (sans Cassandra) : python manage.py test medications"""
from datetime import date, timedelta
from types import SimpleNamespace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.utils.datastructures import MultiValueDict
from rest_framework.exceptions import ValidationError

from medshare_common.photos import MAX_PHOTOS, extract_photos

from .checks import compute_alerts
from .constants import VALIDATION_CHECKLIST
from .serializers import MedicationSubmitSerializer, RejectSerializer, ValidateSerializer


def valid_payload(**overrides):
    data = {
        "name": "Doliprane",
        "dci": "Paracétamol",
        "dosage": "1000 mg",
        "form": "COMPRIME",
        "quantity": 2,
        "lot_number": "AB123-45",
        "expiry_date": (date.today() + timedelta(days=400)).isoformat(),
        "packaging_intact": True,
        "requires_cold_chain": False,
        "governorate": "Sfax",
        "donor_attestation": True,
        "photo": SimpleUploadedFile("boite.jpg", b"fake", content_type="image/jpeg"),
    }
    data.update(overrides)
    return data


@override_settings(MEDICATION_MIN_SHELF_LIFE_DAYS=90)
class SubmitSerializerTests(SimpleTestCase):
    def errors(self, **overrides):
        s = MedicationSubmitSerializer(data=valid_payload(**overrides))
        s.is_valid()
        return s.errors

    def test_valid(self):
        self.assertEqual(self.errors(), {})

    def test_expiry_too_close(self):
        soon = (date.today() + timedelta(days=30)).isoformat()
        self.assertIn("expiry_date", self.errors(expiry_date=soon))

    def test_opened_packaging_refused(self):
        self.assertIn("packaging_intact", self.errors(packaging_intact=False))

    def test_cold_chain_refused(self):
        self.assertIn("requires_cold_chain", self.errors(requires_cold_chain=True))

    def test_attestation_required(self):
        self.assertIn("donor_attestation", self.errors(donor_attestation=False))

    def test_photos_required_and_limited(self):
        def req(n):
            files = MultiValueDict({"photos": [SimpleUploadedFile(f"p{i}.jpg", b"x") for i in range(n)]})
            return SimpleNamespace(FILES=files)
        with self.assertRaises(ValidationError):
            extract_photos(req(0))
        self.assertEqual(len(extract_photos(req(3))), 3)
        with self.assertRaises(ValidationError):
            extract_photos(req(MAX_PHOTOS + 1))
        with self.assertRaises(ValidationError):
            extract_photos(req(2), existing=MAX_PHOTOS - 1)

    def test_quantity_bounds(self):
        self.assertIn("quantity", self.errors(quantity=0))
        self.assertIn("quantity", self.errors(quantity=51))


class StatusAxesTests(SimpleTestCase):
    """Vérification pharmaceutique et disponibilité sont deux axes distincts."""

    def test_mapping(self):
        from .constants import Status, availability_for, verification_for
        cases = {
            Status.SOUMIS: ("PENDING", "UNAVAILABLE"),
            Status.REFUSE: ("REJECTED", "UNAVAILABLE"),
            Status.VALIDE: ("APPROVED", "AVAILABLE"),
            Status.RESERVE: ("APPROVED", "RESERVED"),
            Status.REMIS: ("APPROVED", "DONATED"),
        }
        for status, expected in cases.items():
            self.assertEqual((verification_for(status), availability_for(status)), expected, status)

    def test_withdrawal_keeps_previous_verification(self):
        from .constants import Status, verification_for
        self.assertEqual(verification_for(Status.RETIRE, "APPROVED"), "APPROVED")
        self.assertEqual(verification_for(Status.RETIRE, "PENDING"), "PENDING")


class DecisionSerializerTests(SimpleTestCase):
    def test_validation_requires_full_checklist(self):
        checks = {k: True for k in VALIDATION_CHECKLIST}
        checks["amm_tunisie"] = False
        s = ValidateSerializer(data={"checks": checks, "requires_prescription": False})
        self.assertFalse(s.is_valid())
        self.assertIn("checks", s.errors)

    def test_validation_ok(self):
        checks = {k: True for k in VALIDATION_CHECKLIST}
        s = ValidateSerializer(data={"checks": checks, "requires_prescription": True})
        self.assertTrue(s.is_valid(), s.errors)

    def test_reject_other_needs_comment(self):
        self.assertFalse(RejectSerializer(data={"reason_code": "AUTRE"}).is_valid())
        self.assertTrue(RejectSerializer(data={"reason_code": "EMBALLAGE"}).is_valid())


@override_settings(MEDICATION_NEAR_EXPIRY_DAYS=180)
class AlertTests(SimpleTestCase):
    def med(self, **kw):
        base = dict(name="Doliprane", dci="Paracétamol", form="COMPRIME", quantity=1,
                    expiry_date=date.today() + timedelta(days=400))
        base.update(kw)
        return SimpleNamespace(**base)

    def codes(self, med):
        return {a["code"] for a in compute_alerts(med)}

    def test_no_alert_for_standard_medication(self):
        self.assertEqual(self.codes(self.med()), set())

    def test_controlled_substance_detected_without_accents(self):
        self.assertIn("SUBSTANCE_CONTROLEE_POSSIBLE", self.codes(self.med(name="Tramal", dci="Tramadol")))
        self.assertIn("SUBSTANCE_CONTROLEE_POSSIBLE", self.codes(self.med(dci="Prégabaline")))

    def test_near_expiry_and_injectable(self):
        codes = self.codes(self.med(form="INJECTABLE", expiry_date=date.today() + timedelta(days=100)))
        self.assertEqual(codes, {"PEREMPTION_PROCHE", "FORME_INJECTABLE"})
