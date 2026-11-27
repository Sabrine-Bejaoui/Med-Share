from rest_framework import serializers

from .models import Status
from .services import MAX_MESSAGE, can_decide, messaging_state


class CreateSerializer(serializers.Serializer):
    resource_type = serializers.ChoiceField(choices=["medication", "equipment"])
    resource_id = serializers.UUIDField()
    message = serializers.CharField(max_length=500, required=False, allow_blank=True)
    prescription_attested = serializers.BooleanField(required=False, default=False)


class DecisionSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=3, max_length=500)


class QueueFilterSerializer(serializers.Serializer):
    resource_type = serializers.ChoiceField(choices=["medication", "equipment"], default="medication")
    status = serializers.ChoiceField(choices=list(Status.ALL), default=Status.EN_ATTENTE)


from medshare_common.dates import iso as _iso  # noqa: E402


def request_to_dict(req, viewer, contacts: dict | None = None) -> dict:
    is_beneficiary = viewer.id == req.beneficiary_id
    is_donor = viewer.id == req.donor_id
    data = {
        "id": str(req.id),
        "resource_type": req.resource_type,
        "resource_id": str(req.resource_id),
        "resource_name": req.resource_name,
        "governorate": req.governorate,
        "status": req.status,
        "message": req.message,
        "requires_prescription": bool(req.requires_prescription),
        "prescription_attested": bool(req.prescription_attested),
        "decision_reason": req.decision_reason,
        "decided_at": _iso(req.decided_at),
        "completed_at": _iso(req.completed_at),
        "cancel_reason": req.cancel_reason,
        "created_at": _iso(req.created_at),
        "updated_at": _iso(req.updated_at),
        "resource_photo_url": req.resource_photo,
        "viewer": {
            "is_beneficiary": is_beneficiary,
            "is_donor": is_donor,
            "can_decide": req.status == Status.EN_ATTENTE and can_decide(viewer, req),
            "can_cancel": is_beneficiary and req.status in Status.ACTIVE,
            "can_complete": (is_beneficiary or is_donor) and req.status == Status.APPROUVEE,
        },
    }
    if is_beneficiary or is_donor:
        is_open, reason = messaging_state(req)
        data["participants"] = {"donor": req.donor_name or "Donateur", "beneficiary": req.beneficiary_name or "Bénéficiaire"}
        data["messaging"] = {"open": is_open, "reason": reason}
    if contacts is not None:
        data["contacts"] = contacts
    return data


class MessageSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=MAX_MESSAGE, trim_whitespace=True)


def message_to_dict(msg, req, viewer, other_last_read) -> dict:
    from_me = msg.sender_id == viewer.id
    return {
        "id": str(msg.message_id),
        "body": msg.body,
        "from_me": from_me,
        "sender_role": "donor" if msg.sender_id == req.donor_id else "beneficiary",
        "created_at": _iso(msg.created_at),
        # Lu par l'autre participant (affiché uniquement sur mes propres messages)
        "read": bool(from_me and other_last_read and other_last_read >= msg.created_at),
    }


def conversation_to_dict(item, viewer) -> dict:
    req, last = item["request"], item["last"]
    data = request_to_dict(req, viewer)
    data["unread"] = item["unread"]
    data["last_message"] = {
        "preview": last.preview,
        "at": _iso(last.last_message_at),
        "from_me": last.last_sender_id == viewer.id,
    } if last else None
    return data
