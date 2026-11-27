"""Logique métier du circuit « équipements médicaux ».

  - publication immédiate (DISPONIBLE), sans validation pharmaceutique ;
  - les demandes sont acceptées ou refusées par le DONATEUR (request-service) ;
  - l'administrateur peut retirer une annonce non conforme, avec motif.
"""
import unicodedata
import uuid

from cassandra.cqlengine.query import LWTException
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from medshare_common import photos
from medshare_common.cassandra_db import utcnow_ms
from medshare_common.events import publish_event
from medshare_common.exceptions import Conflict
from medshare_common.roles import ADMIN

from .constants import Status, availability_for
from .models import Equipment, EquipmentByDonor, EquipmentByStatus

SUMMARY_FIELDS = ("title", "category", "condition", "governorate", "photo", "photos", "availability")


def _summary(item) -> dict:
    return {f: getattr(item, f) for f in SUMMARY_FIELDS}


def _publish(event_type, actor, item, **data):
    publish_event(
        event_type,
        actor_id=getattr(actor, "id", None), actor_roles=getattr(actor, "roles", ()),
        resource_type="equipment", resource_id=item.id,
        data={"status": item.status, **data},
    )


def publish(donor, data: dict, photo_files) -> Equipment:
    fields = {k: v for k, v in data.items() if k not in ("photo", "photos", "donor_attestation")}
    fields["description"] = fields.get("description") or None
    saved = photos.save_photos(photo_files, "equipment")
    now = utcnow_ms()
    item_id = uuid.uuid4()
    try:
        item = Equipment.create(id=item_id, donor_id=donor.id, photo=saved[0], photos=saved,
                                status=Status.DISPONIBLE, availability=availability_for(Status.DISPONIBLE),
                                created_at=now, updated_at=now, **fields)
        EquipmentByStatus.create(status=Status.DISPONIBLE, created_at=now, id=item_id,
                                 donor_id=donor.id, **_summary(item))
        EquipmentByDonor.create(donor_id=donor.id, created_at=now, id=item_id,
                                status=Status.DISPONIBLE, **_summary(item))
    except Exception:
        for relative in saved:
            photos.delete_photo(relative)
        raise
    _publish("equipment.published", donor, item, photo_count=len(saved))
    return item


def _sync_summaries(item) -> None:
    summary = _summary(item)
    EquipmentByStatus.objects(status=item.status, created_at=item.created_at, id=item.id).update(**summary)
    EquipmentByDonor.objects(donor_id=item.donor_id, created_at=item.created_at, id=item.id).update(**summary)


def _editable_by(donor, item_id) -> Equipment:
    item = get(item_id)
    if item.donor_id != donor.id:
        raise PermissionDenied("Vous ne pouvez modifier que vos propres annonces.")
    if item.status != Status.DISPONIBLE:
        raise Conflict("Les photos ne sont modifiables que tant que l'annonce est disponible.")
    return item


def add_photos(donor, item_id, photo_files) -> Equipment:
    item = _editable_by(donor, item_id)
    current = photos.all_photos(item)
    if len(current) + len(photo_files) > photos.MAX_PHOTOS:
        raise ValidationError({"photos": f"{photos.MAX_PHOTOS} photos maximum par article."})
    new = current + photos.save_photos(photo_files, "equipment")
    Equipment.objects(id=item.id).update(photos=new, photo=new[0], updated_at=utcnow_ms())
    item = get(item.id)
    _sync_summaries(item)
    return item


def remove_photo(donor, item_id, index: int) -> Equipment:
    item = _editable_by(donor, item_id)
    current = photos.all_photos(item)
    if not 0 <= index < len(current):
        raise NotFound("Photo introuvable.")
    if len(current) == 1:
        raise ValidationError({"photos": "Une annonce doit garder au moins une photo."})
    removed = current.pop(index)
    Equipment.objects(id=item.id).update(photos=current, photo=current[0], updated_at=utcnow_ms())
    photos.delete_photo(removed)
    item = get(item.id)
    _sync_summaries(item)
    return item


def get(item_id) -> Equipment:
    item = Equipment.objects(id=item_id).first()
    if item is None:
        raise NotFound("Équipement introuvable.")
    return item


def get_visible(item_id, viewer) -> Equipment:
    item = get(item_id)
    if item.status == Status.DISPONIBLE or viewer.id == item.donor_id or viewer.has_role(ADMIN):
        return item
    raise NotFound("Équipement introuvable.")


def _normalize(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def catalog(governorate=None, category=None, q=None) -> list:
    needle = _normalize(q) if q else None
    rows = []
    for row in EquipmentByStatus.objects(status=Status.DISPONIBLE).limit(1000):
        if governorate and row.governorate != governorate:
            continue
        if category and row.category != category:
            continue
        if needle and needle not in _normalize(row.title):
            continue
        rows.append(row)
    return rows


def items_of(donor_id) -> list:
    return list(EquipmentByDonor.objects(donor_id=donor_id).limit(500))


def _transition(item, allowed_from: set, new_status: str, **fields) -> Equipment:
    if item.status not in allowed_from:
        raise Conflict(f"Action impossible : l'équipement est au statut {item.status}.")
    old = item.status
    fields.setdefault("availability", availability_for(new_status))
    try:
        Equipment.objects(id=item.id).iff(status=old).update(status=new_status, updated_at=utcnow_ms(), **fields)
    except LWTException:
        raise Conflict("Cet équipement vient d'être modifié par quelqu'un d'autre. Rechargez la page.")
    item = get(item.id)
    EquipmentByStatus.objects(status=old, created_at=item.created_at, id=item.id).delete()
    EquipmentByStatus.create(status=new_status, created_at=item.created_at, id=item.id,
                             donor_id=item.donor_id, **_summary(item))
    EquipmentByDonor.objects(donor_id=item.donor_id, created_at=item.created_at, id=item.id).update(
        status=new_status, removed_reason=item.removed_reason, availability=item.availability,
    )
    return item


def withdraw(donor, item_id) -> Equipment:
    item = get(item_id)
    if item.donor_id != donor.id:
        raise PermissionDenied("Vous ne pouvez retirer que vos propres annonces.")
    item = _transition(item, {Status.DISPONIBLE}, Status.RETIRE)
    _publish("equipment.withdrawn", donor, item, previous_status=Status.DISPONIBLE)
    return item


def remove_by_admin(admin, item_id, reason: str) -> Equipment:
    item = get(item_id)
    previous = item.status
    item = _transition(item, {Status.DISPONIBLE}, Status.RETIRE, removed_by=admin.id, removed_reason=reason)
    _publish("equipment.removed", admin, item, previous_status=previous, reason=reason)
    return item


# --- appels de request-service (l'approbation est décidée par le donateur) ---

def reserve(item_id):
    item = _transition(get(item_id), {Status.DISPONIBLE}, Status.RESERVE)
    _publish("equipment.reserved", None, item, previous_status=Status.DISPONIBLE)
    return item


def release(item_id):
    item = _transition(get(item_id), {Status.RESERVE}, Status.DISPONIBLE)
    _publish("equipment.released", None, item, previous_status=Status.RESERVE)
    return item


def hand_over(item_id):
    item = _transition(get(item_id), {Status.RESERVE}, Status.REMIS)
    _publish("equipment.handed_over", None, item, previous_status=Status.RESERVE)
    return item
