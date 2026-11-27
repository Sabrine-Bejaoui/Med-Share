"""Logique métier du circuit « médicaments ».

Règles :
  - un médicament déposé est SOUMIS et invisible des bénéficiaires ;
  - seul un pharmacien ACTIF le fait passer à VALIDE ou REFUSE (motif obligatoire) ;
  - les alertes automatiques (checks.py) n'influencent jamais le statut ;
  - chaque transition est protégée contre les accès concurrents (transaction légère)
    et publiée sur RabbitMQ pour l'historique.
"""
import logging
import unicodedata
import uuid
from datetime import date

from cassandra.cqlengine.query import LWTException
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from medshare_common.cassandra_db import utcnow_ms
from medshare_common.events import publish_event
from medshare_common.exceptions import Conflict
from medshare_common import internal, photos
from medshare_common.roles import ADMIN, BENEFICIARY, PHARMACIST

from .checks import to_date
from .constants import (
    REJECTION_REASONS, Availability, Status, Verification, availability_for, verification_for,
)
from .models import Medication, MedicationByDonor, MedicationByStatus

logger = logging.getLogger(__name__)

SUMMARY_FIELDS = (
    "name", "dci", "dosage", "form", "quantity", "expiry_date",
    "governorate", "photo", "photos", "requires_prescription",
    "verification_status", "availability", "donor_name",
)


def donor_contact(donor_id) -> dict:
    """Coordonnées du donateur (auth-service) — affichées uniquement au pharmacien / à l'admin."""
    try:
        return internal.call("AUTH_SERVICE_URL", f"/api/auth/internal/users/{donor_id}/contact/")
    except Exception:  # noqa: BLE001 - information d'affichage, non bloquante
        logger.warning("Coordonnées du donateur %s indisponibles", donor_id)
        return {}


def _donor_name(donor_id) -> str | None:
    c = donor_contact(donor_id)
    name = f"{c.get('first_name', '')} {c.get('last_name', '')}".strip()
    return name or None


def _summary(med) -> dict:
    return {field: getattr(med, field) for field in SUMMARY_FIELDS}


def _publish(event_type: str, actor, med, **data) -> None:
    publish_event(
        event_type,
        actor_id=getattr(actor, "id", None),
        actor_roles=getattr(actor, "roles", ()),
        resource_type="medication",
        resource_id=med.id,
        data={"status": med.status, **data},
    )


# ------------------------------------------------------------------ dépôt

def submit(donor, data: dict, photo_files) -> Medication:
    fields = {k: v for k, v in data.items() if k not in ("photo", "photos", "donor_attestation")}
    fields["description"] = fields.get("description") or None
    saved = photos.save_photos(photo_files, "medications")
    now = utcnow_ms()
    med_id = uuid.uuid4()
    try:
        med = Medication.create(
            id=med_id, donor_id=donor.id, photo=saved[0], photos=saved, status=Status.SOUMIS,
            verification_status=Verification.PENDING, availability=Availability.UNAVAILABLE,
            donor_name=_donor_name(donor.id),
            created_at=now, updated_at=now, **fields,
        )
        MedicationByStatus.create(status=Status.SOUMIS, created_at=now, id=med_id,
                                  donor_id=donor.id, **_summary(med))
        MedicationByDonor.create(donor_id=donor.id, created_at=now, id=med_id,
                                 status=Status.SOUMIS, **_summary(med))
    except Exception:
        for relative in saved:
            photos.delete_photo(relative)
        raise
    _publish("medication.submitted", donor, med, donor_attestation=True, photo_count=len(saved))
    return med


# ------------------------------------------------------------------ photos

def _sync_summaries(med) -> None:
    """Recopie les champs résumés dans les tables d'index (après modification des photos)."""
    summary = _summary(med)
    MedicationByStatus.objects(status=med.status, created_at=med.created_at, id=med.id).update(**summary)
    MedicationByDonor.objects(donor_id=med.donor_id, created_at=med.created_at, id=med.id).update(**summary)


def _editable_by(donor, med_id) -> Medication:
    med = get(med_id)
    if med.donor_id != donor.id:
        raise PermissionDenied("Vous ne pouvez modifier que vos propres dons.")
    if med.status != Status.SOUMIS:
        # Après validation, toute modification contournerait l'examen du pharmacien.
        raise Conflict("Les photos ne sont modifiables que tant que le médicament est en vérification.")
    return med


def add_photos(donor, med_id, photo_files) -> Medication:
    med = _editable_by(donor, med_id)
    current = photos.all_photos(med)
    if len(current) + len(photo_files) > photos.MAX_PHOTOS:
        raise ValidationError({"photos": f"{photos.MAX_PHOTOS} photos maximum par article."})
    new = current + photos.save_photos(photo_files, "medications")
    Medication.objects(id=med.id).update(photos=new, photo=new[0], updated_at=utcnow_ms())
    med = get(med.id)
    _sync_summaries(med)
    return med


def remove_photo(donor, med_id, index: int) -> Medication:
    med = _editable_by(donor, med_id)
    current = photos.all_photos(med)
    if not 0 <= index < len(current):
        raise NotFound("Photo introuvable.")
    if len(current) == 1:
        raise ValidationError({"photos": "Un article doit garder au moins une photo."})
    removed = current.pop(index)
    Medication.objects(id=med.id).update(photos=current, photo=current[0], updated_at=utcnow_ms())
    photos.delete_photo(removed)
    med = get(med.id)
    _sync_summaries(med)
    return med


# ------------------------------------------------------------------ lecture

def get(med_id) -> Medication:
    med = Medication.objects(id=med_id).first()
    if med is None:
        raise NotFound("Médicament introuvable.")
    return med


def _is_listable(expiry, today: date) -> bool:
    return to_date(expiry) > today


def get_visible(med_id, viewer) -> Medication:
    """Retourne le médicament si `viewer` a le droit de le voir, sinon 404.

    (404 plutôt que 403 : on ne révèle pas l'existence d'un dépôt non validé.)
    """
    med = get(med_id)
    if viewer.has_role(PHARMACIST, ADMIN) or viewer.id == med.donor_id:
        return med
    if (viewer.has_role(BENEFICIARY) and med.status == Status.VALIDE
            and _is_listable(med.expiry_date, date.today())):
        return med
    raise NotFound("Médicament introuvable.")


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def catalog(governorate: str | None = None, q: str | None = None) -> list:
    """Médicaments VALIDÉS et non périmés, les plus récents d'abord."""
    today = date.today()
    needle = _normalize(q) if q else None
    results = []
    for row in MedicationByStatus.objects(status=Status.VALIDE).limit(1000):
        if not _is_listable(row.expiry_date, today):
            continue
        if governorate and row.governorate != governorate:
            continue
        if needle and needle not in f"{_normalize(row.name)} {_normalize(row.dci)}":
            continue
        results.append(row)
    return results


def review_queue() -> list:
    """Dépôts en attente de vérification, les plus anciens d'abord."""
    rows = list(MedicationByStatus.objects(status=Status.SOUMIS).limit(1000))
    rows.reverse()
    # Dépôts antérieurs à l'enregistrement du nom du donateur : complétés à la volée.
    names = {}
    for row in rows:
        if not row.donor_name:
            if row.donor_id not in names:
                names[row.donor_id] = _donor_name(row.donor_id)
            row.donor_name = names[row.donor_id]
    return rows


def donations_of(donor_id) -> list:
    return list(MedicationByDonor.objects(donor_id=donor_id).limit(500))


# ------------------------------------------------------------------ transitions

def _transition(med: Medication, allowed_from: set, new_status: str, **fields) -> Medication:
    if med.status not in allowed_from:
        raise Conflict(f"Action impossible : le médicament est au statut {med.status}.")
    old_status = med.status
    # Les deux axes (vérification pharmaceutique / disponibilité) sont recalculés à chaque transition.
    fields.setdefault("verification_status", verification_for(new_status, med.verification_status))
    fields.setdefault("availability", availability_for(new_status))
    try:
        Medication.objects(id=med.id).iff(status=old_status).update(
            status=new_status, updated_at=utcnow_ms(), **fields
        )
    except LWTException:
        raise Conflict("Ce médicament vient d'être modifié par quelqu'un d'autre. Rechargez la page.")

    med = get(med.id)
    MedicationByStatus.objects(status=old_status, created_at=med.created_at, id=med.id).delete()
    MedicationByStatus.create(status=new_status, created_at=med.created_at, id=med.id,
                              donor_id=med.donor_id, **_summary(med))
    MedicationByDonor.objects(donor_id=med.donor_id, created_at=med.created_at, id=med.id).update(
        status=new_status,
        rejection_reason=med.rejection_reason,
        **_summary(med),
    )
    return med


def validate(pharmacist, med_id, data: dict) -> Medication:
    med = get(med_id)
    if to_date(med.expiry_date) <= date.today():
        raise ValidationError({"expiry_date": "Ce médicament est périmé : il ne peut pas être validé."})
    med = _transition(
        med, {Status.SOUMIS}, Status.VALIDE,
        reviewed_by=pharmacist.id,
        reviewed_at=utcnow_ms(),
        review_checks=data["checks"],
        review_note=data.get("note") or None,
        requires_prescription=data["requires_prescription"],
    )
    _publish("medication.validated", pharmacist, med,
             previous_status=Status.SOUMIS, requires_prescription=med.requires_prescription)
    return med


def reject(pharmacist, med_id, reason_code: str, comment: str | None) -> Medication:
    label = REJECTION_REASONS[reason_code]
    reason = f"{label} : {comment}" if comment else label
    med = _transition(
        get(med_id), {Status.SOUMIS}, Status.REFUSE,
        reviewed_by=pharmacist.id,
        reviewed_at=utcnow_ms(),
        rejection_code=reason_code,
        rejection_reason=reason,
    )
    _publish("medication.rejected", pharmacist, med, previous_status=Status.SOUMIS, reason_code=reason_code)
    return med


def withdraw(donor, med_id) -> Medication:
    med = get(med_id)
    if med.donor_id != donor.id:
        raise PermissionDenied("Vous ne pouvez retirer que vos propres dons.")
    previous = med.status
    med = _transition(med, {Status.SOUMIS, Status.VALIDE}, Status.RETIRE, withdrawn_at=utcnow_ms())
    _publish("medication.withdrawn", donor, med, previous_status=previous)
    return med


# ------------------------------------------------------------------ appels de request-service

def reserve(med_id) -> Medication:
    """Une demande vient d'être approuvée par un pharmacien : VALIDE → RESERVE.

    La transaction légère garantit qu'une seule demande peut réserver le médicament.
    """
    med = get(med_id)
    if to_date(med.expiry_date) <= date.today():
        raise Conflict("Ce médicament est périmé.")
    med = _transition(med, {Status.VALIDE}, Status.RESERVE)
    _publish("medication.reserved", None, med, previous_status=Status.VALIDE)
    return med


def release(med_id) -> Medication:
    """La demande approuvée est annulée : RESERVE → VALIDE."""
    med = _transition(get(med_id), {Status.RESERVE}, Status.VALIDE)
    _publish("medication.released", None, med, previous_status=Status.RESERVE)
    return med


def hand_over(med_id) -> Medication:
    """La remise a été confirmée : RESERVE → REMIS."""
    med = _transition(get(med_id), {Status.RESERVE}, Status.REMIS)
    _publish("medication.handed_over", None, med, previous_status=Status.RESERVE)
    return med


def expire_overdue() -> int:
    """Passe à EXPIRE les dépôts SOUMIS ou VALIDE dont la date est atteinte (tâche planifiée)."""
    today = date.today()
    count = 0
    for status in (Status.SOUMIS, Status.VALIDE):
        for row in list(MedicationByStatus.objects(status=status)):
            if to_date(row.expiry_date) <= today:
                try:
                    med = _transition(get(row.id), {status}, Status.EXPIRE)
                except Conflict:
                    continue
                _publish("medication.expired", None, med, previous_status=status)
                count += 1
    return count
