from rest_framework import serializers

from medshare_common.photos import photo_url, photo_urls
from medshare_common.roles import ADMIN
from medshare_common.tunisia import GOVERNORATES

from .constants import CATEGORIES, CONDITIONS, VERIFICATION_NOT_REQUIRED, availability_for


class EquipmentPublishSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    category = serializers.ChoiceField(choices=list(CATEGORIES.items()))
    condition = serializers.ChoiceField(choices=list(CONDITIONS.items()))
    description = serializers.CharField(max_length=1500, required=False, allow_blank=True)
    governorate = serializers.ChoiceField(choices=GOVERNORATES)
    # Photos (1 à 6, champ « photos ») lues dans request.FILES par la vue.
    donor_attestation = serializers.BooleanField()

    def validate_donor_attestation(self, value):
        if not value:
            raise serializers.ValidationError(
                "Vous devez attester que l'équipement vous appartient, est propre et fonctionne."
            )
        return value


class RemoveSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=500)


class CatalogFilterSerializer(serializers.Serializer):
    governorate = serializers.ChoiceField(choices=GOVERNORATES, required=False)
    category = serializers.ChoiceField(choices=list(CATEGORIES.items()), required=False)
    q = serializers.CharField(max_length=60, required=False, allow_blank=True)


from medshare_common.dates import iso as _iso  # noqa: E402


def summary_to_dict(row) -> dict:
    data = {
        "id": str(row.id),
        "title": row.title,
        "category": row.category,
        "category_label": CATEGORIES.get(row.category, row.category),
        "condition": row.condition,
        "condition_label": CONDITIONS.get(row.condition, row.condition),
        "governorate": row.governorate,
        "photo_url": photo_url(row.photo),
        "photo_urls": photo_urls(row),
        "created_at": _iso(row.created_at),
    }
    if getattr(row, "status", None):
        data["status"] = row.status
        data["availability"] = row.availability or availability_for(row.status)
        data["verification_status"] = VERIFICATION_NOT_REQUIRED
    if getattr(row, "removed_reason", None):
        data["removed_reason"] = row.removed_reason
    return data


def equipment_to_dict(item, viewer) -> dict:
    data = {
        **summary_to_dict(item),
        "description": item.description,
        "status": item.status,
        "is_mine": viewer.id == item.donor_id,
    }
    if viewer.id == item.donor_id or viewer.has_role(ADMIN):
        data.update({"removed_reason": item.removed_reason, "updated_at": _iso(item.updated_at)})
    if viewer.has_role(ADMIN):
        data["donor_id"] = str(item.donor_id)
    return data
