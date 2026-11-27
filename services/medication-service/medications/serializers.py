from datetime import date, timedelta

from django.conf import settings
from rest_framework import serializers

from medshare_common.roles import ADMIN, PHARMACIST
from medshare_common.tunisia import GOVERNORATES

from .checks import compute_alerts, to_date
from .constants import FORMS, REJECTION_REASONS, VALIDATION_CHECKLIST, Status, availability_for, verification_for
from medshare_common.photos import photo_url, photo_urls


def min_expiry_date(today: date | None = None) -> date:
    return (today or date.today()) + timedelta(days=settings.MEDICATION_MIN_SHELF_LIFE_DAYS)


from medshare_common.dates import iso as _iso  # noqa: E402


# ------------------------------------------------------------------ entrées

class MedicationSubmitSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    dci = serializers.CharField(max_length=120)
    dosage = serializers.CharField(max_length=60)
    form = serializers.ChoiceField(choices=list(FORMS.items()))
    quantity = serializers.IntegerField(min_value=1, max_value=50)
    lot_number = serializers.RegexField(
        r"^[A-Za-z0-9./-]{2,30}$",
        error_messages={"invalid": "Numéro de lot invalide (lettres, chiffres, . / -)."},
    )
    expiry_date = serializers.DateField()
    packaging_intact = serializers.BooleanField()
    requires_cold_chain = serializers.BooleanField()
    governorate = serializers.ChoiceField(choices=GOVERNORATES)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    # Les photos (1 à 6, champ « photos ») sont lues dans request.FILES par la vue.
    donor_attestation = serializers.BooleanField()

    def validate_expiry_date(self, value):
        minimum = min_expiry_date()
        if value < minimum:
            raise serializers.ValidationError(
                f"La date de péremption doit être au moins le {minimum:%d/%m/%Y} "
                f"({settings.MEDICATION_MIN_SHELF_LIFE_DAYS} jours minimum)."
            )
        return value

    def validate_packaging_intact(self, value):
        if not value:
            raise serializers.ValidationError(
                "Seuls les médicaments dans leur emballage d'origine scellé sont acceptés."
            )
        return value

    def validate_requires_cold_chain(self, value):
        if value:
            raise serializers.ValidationError(
                "Les médicaments nécessitant la chaîne du froid ne peuvent pas être donnés."
            )
        return value

    def validate_donor_attestation(self, value):
        if not value:
            raise serializers.ValidationError(
                "Vous devez attester que le médicament vous appartient, n'a pas été ouvert "
                "et a été conservé selon les indications de la notice."
            )
        return value


class ValidateSerializer(serializers.Serializer):
    checks = serializers.DictField(child=serializers.BooleanField())
    requires_prescription = serializers.BooleanField()
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True)

    def validate_checks(self, value):
        missing = [label for key, label in VALIDATION_CHECKLIST.items() if value.get(key) is not True]
        if missing:
            raise serializers.ValidationError(
                ["Points à attester avant validation :"] + missing
            )
        return {key: True for key in VALIDATION_CHECKLIST}


class RejectSerializer(serializers.Serializer):
    reason_code = serializers.ChoiceField(choices=list(REJECTION_REASONS.items()))
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["reason_code"] == "AUTRE" and not attrs.get("comment"):
            raise serializers.ValidationError({"comment": "Précisez le motif du refus."})
        return attrs


class CatalogFilterSerializer(serializers.Serializer):
    governorate = serializers.ChoiceField(choices=GOVERNORATES, required=False)
    q = serializers.CharField(max_length=60, required=False, allow_blank=True)


# ------------------------------------------------------------------ sorties

def _is_staff(viewer) -> bool:
    return viewer.is_active and viewer.has_role(PHARMACIST, ADMIN)


def summary_to_dict(row, request, *, with_alerts: bool = False) -> dict:
    data = {
        "id": str(row.id),
        "name": row.name,
        "dci": row.dci,
        "dosage": row.dosage,
        "form": row.form,
        "form_label": FORMS.get(row.form, row.form),
        "quantity": row.quantity,
        "expiry_date": _iso(row.expiry_date),
        "governorate": row.governorate,
        "photo_url": photo_url(row.photo),
        "photo_urls": photo_urls(row),
        "requires_prescription": row.requires_prescription,
        "created_at": _iso(row.created_at),
    }
    if hasattr(row, "status") and row.status:
        data["status"] = row.status
        data.update(_axes(row))
    if getattr(row, "rejection_reason", None):
        data["rejection_reason"] = row.rejection_reason
    if with_alerts:  # file du pharmacien uniquement
        data["alerts"] = compute_alerts(row)
        data["donor_name"] = row.donor_name
    return data


def _axes(obj) -> dict:
    """Statut de vérification et disponibilité (recalculés pour les articles antérieurs à la v3)."""
    return {
        "verification_status": obj.verification_status or verification_for(obj.status),
        "availability": obj.availability or availability_for(obj.status),
    }


def medication_to_dict(med, request, viewer, donor: dict | None = None) -> dict:
    data = {
        "id": str(med.id),
        "name": med.name,
        "dci": med.dci,
        "dosage": med.dosage,
        "form": med.form,
        "form_label": FORMS.get(med.form, med.form),
        "quantity": med.quantity,
        "lot_number": med.lot_number,          # utile en cas de rappel de lot
        "expiry_date": _iso(med.expiry_date),
        "governorate": med.governorate,
        "description": med.description,
        "photo_url": photo_url(med.photo),
        "photo_urls": photo_urls(med),
        "status": med.status,
        "requires_prescription": med.requires_prescription,
        "created_at": _iso(med.created_at),
        "is_mine": viewer.id == med.donor_id,
        **_axes(med),
    }
    is_owner = viewer.id == med.donor_id
    staff = _is_staff(viewer)
    if is_owner or staff:
        data.update({
            "packaging_intact": med.packaging_intact,
            "requires_cold_chain": med.requires_cold_chain,
            "rejection_code": med.rejection_code,
            "rejection_reason": med.rejection_reason,
            "reviewed_at": _iso(med.reviewed_at),
            "updated_at": _iso(med.updated_at),
        })
    if staff:
        data.update({
            "donor_id": str(med.donor_id),
            "reviewed_by": str(med.reviewed_by) if med.reviewed_by else None,
            "review_checks": dict(med.review_checks or {}),
            "review_note": med.review_note,
            "donor_name": med.donor_name,
        })
        if donor:
            data["donor"] = {k: donor.get(k) for k in ("first_name", "last_name", "email", "phone", "governorate")}
        if med.status == Status.SOUMIS:
            data["alerts"] = compute_alerts(med)
    return data
