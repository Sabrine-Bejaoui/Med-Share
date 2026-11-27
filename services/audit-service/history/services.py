import json
from datetime import datetime
from zoneinfo import ZoneInfo

from cassandra.cqlengine.query import LWTException

from medshare_common.roles import ADMIN

from .models import Event, EventByActor, EventByDay, EventByResource

TUNIS = ZoneInfo("Africa/Tunis")

LABELS = {
    "user.registered": "Inscription",
    "user.pharmacist_activated": "Pharmacien vérifié et activé",
    "user.status_changed": "Changement de statut du compte",
    "medication.submitted": "Médicament déposé",
    "medication.validated": "Médicament validé par un pharmacien",
    "medication.rejected": "Médicament refusé par un pharmacien",
    "medication.withdrawn": "Médicament retiré par le donateur",
    "medication.reserved": "Médicament réservé",
    "medication.released": "Réservation du médicament annulée",
    "medication.handed_over": "Médicament remis",
    "medication.expired": "Médicament périmé",
    "equipment.published": "Équipement publié",
    "equipment.withdrawn": "Équipement retiré par le donateur",
    "equipment.removed": "Annonce retirée par l'administrateur",
    "equipment.reserved": "Équipement réservé",
    "equipment.released": "Réservation de l'équipement annulée",
    "equipment.handed_over": "Équipement remis",
    "request.created": "Demande envoyée",
    "request.approved": "Demande approuvée",
    "request.rejected": "Demande refusée",
    "request.cancelled": "Demande annulée",
    "request.completed": "Remise confirmée",
    "message.sent": "Message envoyé (contenu non conservé dans l'historique)",
    "user.password_changed": "Mot de passe modifié",
}


def local_day(moment: datetime) -> str:
    return moment.astimezone(TUNIS).date().isoformat()


def store(event: dict) -> bool:
    """Enregistre un événement. Retourne False s'il était déjà connu (message rejoué)."""
    occurred_at = datetime.fromisoformat(event["occurred_at"])
    actor = event.get("actor") or {}
    res = event.get("resource") or {}
    fields = dict(
        type=event["type"],
        actor_id=actor.get("id"),
        actor_roles=actor.get("roles") or [],
        resource_type=res.get("type"),
        resource_id=res.get("id"),
        data=json.dumps(event.get("data") or {}, ensure_ascii=False),
    )
    try:
        Event.if_not_exists().create(event_id=event["event_id"], occurred_at=occurred_at, **fields)
    except LWTException:
        return False
    common = dict(occurred_at=occurred_at, event_id=event["event_id"], **fields)
    EventByDay.create(day=local_day(occurred_at), **common)
    if fields["resource_id"]:
        EventByResource.create(key=fields["resource_id"], **common)
    if fields["actor_id"]:
        EventByActor.create(key=fields["actor_id"], **common)
    return True


def to_dict(row) -> dict:
    data = json.loads(row.data or "{}")
    return {
        "event_id": row.event_id,
        "type": row.type,
        "label": LABELS.get(row.type, row.type),
        "occurred_at": row.occurred_at.isoformat() + ("Z" if row.occurred_at.tzinfo is None else ""),
        "actor_id": row.actor_id,
        "actor_roles": list(row.actor_roles or []),
        "resource_type": row.resource_type,
        "resource_id": row.resource_id,
        "data": data,
    }


def visible_for(user, items: list) -> list:
    """L'administrateur voit tout ; le pharmacien voit la vérification des médicaments
    (et non les demandes ni les conversations entre donateurs et bénéficiaires)."""
    if user.has_role(ADMIN):
        return items
    return [i for i in items if i["resource_type"] == "medication"]


def by_day(day: str):
    return [to_dict(r) for r in EventByDay.objects(day=day).limit(1000)]


def by_resource(resource_id: str):
    return [to_dict(r) for r in EventByResource.objects(key=resource_id).limit(500)]


def for_user(user_id: str):
    """Mes actions + ce qui a été fait sur mon compte."""
    seen, items = set(), []
    for row in list(EventByActor.objects(key=user_id).limit(300)) + list(EventByResource.objects(key=user_id).limit(100)):
        if row.event_id not in seen:
            seen.add(row.event_id)
            items.append(to_dict(row))
    items.sort(key=lambda i: i["occurred_at"], reverse=True)
    return items
