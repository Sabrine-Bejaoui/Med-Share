from rest_framework import serializers

from medshare_common.passwords import password_errors
from medshare_common.roles import (
    ALL_ROLES, PHARMACIST, SELF_REGISTRABLE_ROLES, AccountStatus, validate_role_combination,
)
from medshare_common.tunisia import GOVERNORATES, PHONE_REGEX

PHONE_ERROR = {"invalid": "Numéro tunisien attendu : 8 chiffres, préfixe +216 facultatif."}


from medshare_common.dates import iso as _iso  # noqa: E402


def user_to_dict(user) -> dict:
    """Représentation d'un compte (users)."""
    return {
        "id": str(user.id),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone": user.phone,
        "governorate": user.governorate,
        "roles": sorted(user.roles or []),
        "status": user.status,
        "status_reason": user.status_reason,
        "license_number": user.license_number,
        "created_at": _iso(user.created_at),
        "last_login_at": _iso(user.last_login_at),
        "password_changed_at": _iso(user.password_changed_at),
    }


def role_row_to_dict(row) -> dict:
    """Représentation d'une ligne users_by_role (liste administrateur)."""
    return {
        "id": str(row.user_id),
        "role": row.role,
        "email": row.email,
        "first_name": row.first_name,
        "last_name": row.last_name,
        "governorate": row.governorate,
        "license_number": row.license_number,
        "status": row.status,
        "created_at": _iso(row.created_at),
    }


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    phone = serializers.RegexField(PHONE_REGEX, required=False, allow_blank=True, error_messages=PHONE_ERROR)
    governorate = serializers.ChoiceField(choices=GOVERNORATES)
    roles = serializers.ListField(
        child=serializers.ChoiceField(choices=sorted(SELF_REGISTRABLE_ROLES)),
        allow_empty=False, max_length=2,
    )
    license_number = serializers.RegexField(
        r"^[A-Za-z0-9/-]{3,20}$", required=False, allow_blank=True,
        error_messages={"invalid": "Numéro d'inscription à l'Ordre invalide (3 à 20 caractères)."},
    )
    consent = serializers.BooleanField()

    def validate_email(self, value):
        return value.strip().lower()

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError(
                "Le consentement au traitement de vos données personnelles est obligatoire."
            )
        return value

    def validate(self, attrs):
        roles = set(attrs["roles"])
        error = validate_role_combination(roles)
        if error:
            raise serializers.ValidationError({"roles": error})
        attrs["roles"] = roles

        if PHARMACIST in roles:
            if not attrs.get("license_number"):
                raise serializers.ValidationError(
                    {"license_number": "Le numéro d'inscription à l'Ordre des pharmaciens est obligatoire."}
                )
        else:
            attrs["license_number"] = None

        errors = password_errors(attrs["password"])
        if errors:
            raise serializers.ValidationError({"password": errors})
        return attrs


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(trim_whitespace=False, max_length=128)
    new_password = serializers.CharField(trim_whitespace=False, max_length=128)
    new_password_confirm = serializers.CharField(trim_whitespace=False, max_length=128)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": ["Les deux mots de passe ne correspondent pas."]})
        errors = password_errors(attrs["new_password"])
        if errors:
            raise serializers.ValidationError({"new_password": errors})
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)

    def validate_email(self, value):
        return value.strip().lower()


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ProfileSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=80, required=False)
    last_name = serializers.CharField(max_length=80, required=False)
    phone = serializers.RegexField(PHONE_REGEX, required=False, allow_blank=True, error_messages=PHONE_ERROR)
    governorate = serializers.ChoiceField(choices=GOVERNORATES, required=False)


class UserFilterSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=sorted(ALL_ROLES), required=False)
    status = serializers.ChoiceField(choices=sorted(AccountStatus.ALL), required=False)


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[AccountStatus.ACTIVE, AccountStatus.SUSPENDED])
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["status"] == AccountStatus.SUSPENDED and not attrs.get("reason"):
            raise serializers.ValidationError({"reason": "Le motif est obligatoire pour une suspension."})
        return attrs
