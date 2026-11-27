"""Tests unitaires (sans Cassandra) : python manage.py test accounts"""
import uuid
from types import SimpleNamespace

import jwt
from django.test import SimpleTestCase

from medshare_common import tokens
from medshare_common.authentication import TokenUser
from medshare_common.permissions import IsDonor, IsPharmacist

from .serializers import PasswordChangeSerializer, RegisterSerializer

VALID = {
    "email": "  Amine.Test@Example.TN ",
    "password": "Medshare#2026",
    "first_name": "Amine",
    "last_name": "Test",
    "governorate": "Sfax",
    "roles": ["DONOR", "BENEFICIARY"],
    "consent": True,
}


class RegisterSerializerTests(SimpleTestCase):
    def check(self, **overrides):
        serializer = RegisterSerializer(data={**VALID, **overrides})
        return serializer.is_valid(), serializer

    def test_member_can_be_donor_and_beneficiary(self):
        ok, s = self.check()
        self.assertTrue(ok, s.errors)
        self.assertEqual(s.validated_data["roles"], {"DONOR", "BENEFICIARY"})
        self.assertEqual(s.validated_data["email"], "amine.test@example.tn")

    def test_pharmacist_cannot_be_combined(self):
        ok, s = self.check(roles=["PHARMACIST", "DONOR"], license_number="TN12345")
        self.assertFalse(ok)
        self.assertIn("roles", s.errors)

    def test_pharmacist_requires_license(self):
        ok, s = self.check(roles=["PHARMACIST"])
        self.assertFalse(ok)
        self.assertIn("license_number", s.errors)

    def test_admin_cannot_self_register(self):
        ok, s = self.check(roles=["ADMIN"])
        self.assertFalse(ok)
        self.assertIn("roles", s.errors)

    def test_consent_is_mandatory(self):
        ok, s = self.check(consent=False)
        self.assertFalse(ok)
        self.assertIn("consent", s.errors)

    def test_weak_password_rejected(self):
        ok, s = self.check(password="12345678")
        self.assertFalse(ok)
        self.assertIn("password", s.errors)

    def test_unknown_governorate_rejected(self):
        ok, s = self.check(governorate="Paris")
        self.assertFalse(ok)


class PasswordChangeSerializerTests(SimpleTestCase):
    def check(self, **kw):
        data = {"current_password": "Ancien-Mdp-1", "new_password": "Nouveau-Mdp-2026", "new_password_confirm": "Nouveau-Mdp-2026"}
        data.update(kw)
        s = PasswordChangeSerializer(data=data)
        return s.is_valid(), s.errors

    def test_valid(self):
        ok, errors = self.check()
        self.assertTrue(ok, errors)

    def test_confirmation_must_match(self):
        ok, errors = self.check(new_password_confirm="Autre-Mdp-2026")
        self.assertFalse(ok)
        self.assertIn("new_password_confirm", errors)

    def test_policy_messages_in_french(self):
        ok, errors = self.check(new_password="12345678", new_password_confirm="12345678")
        self.assertFalse(ok)
        self.assertTrue(any("chiffres" in m or "courant" in m for m in errors["new_password"]))

    def test_token_carries_version(self):
        token, _, _ = tokens.create_token(user_id=uuid.uuid4(), email="a@b.tn", roles={"DONOR"},
                                          status="ACTIVE", token_type=tokens.REFRESH, token_version=3)
        self.assertEqual(tokens.decode_token(token, tokens.REFRESH)["tv"], 3)


class TokenTests(SimpleTestCase):
    def make(self, token_type, status="ACTIVE", roles=("DONOR",)):
        token, _, _ = tokens.create_token(
            user_id=uuid.uuid4(), email="a@b.tn", roles=set(roles), status=status, token_type=token_type
        )
        return token

    def test_roundtrip(self):
        payload = tokens.decode_token(self.make(tokens.ACCESS), tokens.ACCESS)
        self.assertEqual(payload["roles"], ["DONOR"])

    def test_refresh_token_rejected_as_access(self):
        with self.assertRaises(jwt.InvalidTokenError):
            tokens.decode_token(self.make(tokens.REFRESH), tokens.ACCESS)


class PermissionTests(SimpleTestCase):
    def request_for(self, roles, status):
        payload = {"sub": str(uuid.uuid4()), "roles": list(roles), "status": status}
        return SimpleNamespace(user=TokenUser(payload))

    def test_pending_pharmacist_has_no_rights(self):
        req = self.request_for(["PHARMACIST"], "PENDING_VERIFICATION")
        self.assertFalse(IsPharmacist().has_permission(req, None))

    def test_active_pharmacist_has_rights(self):
        req = self.request_for(["PHARMACIST"], "ACTIVE")
        self.assertTrue(IsPharmacist().has_permission(req, None))

    def test_member_is_not_pharmacist(self):
        req = self.request_for(["DONOR", "BENEFICIARY"], "ACTIVE")
        self.assertTrue(IsDonor().has_permission(req, None))
        self.assertFalse(IsPharmacist().has_permission(req, None))

    def test_anonymous_denied(self):
        self.assertFalse(IsDonor().has_permission(SimpleNamespace(user=None), None))
