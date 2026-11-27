"""Tests unitaires (sans Cassandra) : python manage.py test equipment"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from .serializers import EquipmentPublishSerializer, RemoveSerializer


def payload(**overrides):
    data = {
        "title": "Fauteuil roulant pliable",
        "category": "FAUTEUIL_ROULANT",
        "condition": "BON",
        "governorate": "Nabeul",
        "donor_attestation": True,
        "photo": SimpleUploadedFile("f.jpg", b"x", content_type="image/jpeg"),
    }
    data.update(overrides)
    return data


class PublishSerializerTests(SimpleTestCase):
    def test_valid(self):
        s = EquipmentPublishSerializer(data=payload())
        self.assertTrue(s.is_valid(), s.errors)

    def test_attestation_required(self):
        s = EquipmentPublishSerializer(data=payload(donor_attestation=False))
        self.assertFalse(s.is_valid())
        self.assertIn("donor_attestation", s.errors)

    def test_unknown_category(self):
        self.assertFalse(EquipmentPublishSerializer(data=payload(category="VOITURE")).is_valid())

    def test_admin_removal_needs_reason(self):
        self.assertFalse(RemoveSerializer(data={"reason": ""}).is_valid())
        self.assertTrue(RemoveSerializer(data={"reason": "Annonce commerciale"}).is_valid())
