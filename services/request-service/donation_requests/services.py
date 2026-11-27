"""Logique métier des demandes (donateur ↔ bénéficiaire).

Séparation des rôles :
  - le PHARMACIEN vérifie l'article (medication-service) : seuls les articles
    approuvés et disponibles peuvent être demandés. Son rôle s'arrête là ;
  - la DEMANDE (accepter, refuser, remettre) et la CONVERSATION appartiennent
    au donateur et au bénéficiaire, pour les médicaments comme pour les équipements.

Statut de la demande (distinct du statut de vérification de l'article) :
  EN_ATTENTE (PENDING) → APPROUVEE (ACCEPTED) → REMISE_CONFIRMEE (COMPLETED)
                       → REFUSEE (REJECTED) | ANNULEE (CANCELLED)

Une seule demande acceptée par article : l'acceptation commence par
« réserver » la ressource dans son service (transaction légère côté Cassandra) ;
si la réservation échoue, la demande n'est pas approuvée.
La remise est organisée par le donateur et le bénéficiaire eux-mêmes.
"""
import logging
import uuid

from cassandra.cqlengine import connection
from cassandra.cqlengine.query import LWTException
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from medshare_common import internal
from medshare_common.cassandra_db import utcnow_ms
from medshare_common.events import publish_event
from medshare_common.exceptions import Conflict
from medshare_common.roles import ADMIN, DONOR

from .models import (
    ConversationLast, ConversationRead, ConversationUnread, DonationRequest, Message,
    RequestByBeneficiary, RequestByDonor, RequestByQueue, RequestByResource, Status,
)

logger = logging.getLogger(__name__)

RESOURCE_SERVICES = {
    "medication": ("MEDICATION_SERVICE_URL", "/api/medications/internal/"),
    "equipment": ("EQUIPMENT_SERVICE_URL", "/api/equipment/internal/"),
}
AUTO_REJECT_REASON = "Ressource attribuée à une autre demande."


# ------------------------------------------------------------------ ressources distantes

def resource(resource_type: str, resource_id, action: str | None = None) -> dict:
    env_name, prefix = RESOURCE_SERVICES[resource_type]
    path = f"{prefix}{resource_id}/" + (f"{action}/" if action else "")
    try:
        return internal.call(env_name, path, "POST" if action else "GET")
    except internal.InternalError as exc:
        if exc.status == 404:
            raise NotFound("Ressource introuvable.")
        if exc.status == 409:
            raise Conflict(exc.detail or "Cette ressource n'est plus disponible.")
        raise ValidationError(exc.detail or "Requête refusée par le service de la ressource.")


def contact(user_id) -> dict | None:
    try:
        return internal.call("AUTH_SERVICE_URL", f"/api/auth/internal/users/{user_id}/contact/")
    except Exception:  # noqa: BLE001 - les coordonnées sont un plus, pas bloquantes
        logger.exception("Coordonnées indisponibles pour %s", user_id)
        return None


# ------------------------------------------------------------------ outils

def _queue(resource_type, status) -> str:
    return f"{resource_type}:{status}"


def _publish(event_type, actor, req, **data):
    publish_event(
        event_type,
        actor_id=getattr(actor, "id", None), actor_roles=getattr(actor, "roles", ()),
        resource_type="request", resource_id=req.id,
        data={"status": req.status, "resource_type": req.resource_type,
              "resource_id": str(req.resource_id), **data},
    )


def get(request_id) -> DonationRequest:
    req = DonationRequest.objects(id=request_id).first()
    if req is None:
        raise NotFound("Demande introuvable.")
    return req


def _load(ids) -> list:
    ids = list(ids)
    if not ids:
        return []
    rows = list(DonationRequest.objects(id__in=ids[:300]))
    rows.sort(key=lambda r: r.created_at, reverse=True)
    return rows


def can_decide(user, req) -> bool:
    """Seul le donateur propriétaire de l'article accepte ou refuse une demande
    (médicament ou équipement) : le pharmacien n'intervient plus après la vérification."""
    return user.is_active and user.has_role(DONOR) and user.id == req.donor_id


def can_view(user, req) -> bool:
    """Donateur et bénéficiaire concernés ; l'administrateur pour la supervision."""
    return user.id in (req.beneficiary_id, req.donor_id) or user.has_role(ADMIN)


def get_visible(user, request_id) -> DonationRequest:
    req = get(request_id)
    if not (user.is_active and can_view(user, req)):
        raise NotFound("Demande introuvable.")
    return req


def _transition(req, allowed_from, new_status, **fields) -> DonationRequest:
    if req.status not in allowed_from:
        raise Conflict(f"Action impossible : la demande est au statut {req.status}.")
    old = req.status
    try:
        DonationRequest.objects(id=req.id).iff(status=old).update(
            status=new_status, updated_at=utcnow_ms(), **fields)
    except LWTException:
        raise Conflict("Cette demande vient d'être modifiée. Rechargez la page.")
    RequestByQueue.objects(queue=_queue(req.resource_type, old), created_at=req.created_at, id=req.id).delete()
    RequestByQueue.create(queue=_queue(req.resource_type, new_status), created_at=req.created_at, id=req.id)
    return get(req.id)


# ------------------------------------------------------------------ cas d'usage

def _display_name(user_id) -> str:
    """Prénom + initiale du nom : suffisant pour échanger, sans exposer l'identité complète."""
    c = contact(user_id) or {}
    first, last = (c.get("first_name") or "").strip(), (c.get("last_name") or "").strip()
    return f"{first} {last[:1]}.".strip() if first else "Utilisateur MedShare"


def active_request_of(beneficiary_id, resource_id) -> DonationRequest | None:
    for row in RequestByResource.objects(resource_id=resource_id):
        other = DonationRequest.objects(id=row.id).first()
        if other and other.beneficiary_id == beneficiary_id and other.status in Status.ACTIVE:
            return other
    return None


def create(beneficiary, data: dict) -> tuple[DonationRequest, bool]:
    """Crée la demande (et donc la conversation) ; retourne (demande, créée ?).

    Si le bénéficiaire a déjà une demande en cours pour cet article, elle est
    renvoyée telle quelle : pas de conversation en double.
    """
    rtype, rid = data["resource_type"], data["resource_id"]
    res = resource(rtype, rid)
    existing = active_request_of(beneficiary.id, rid)
    if existing:
        return existing, False
    if not res["available"]:
        # Pour un médicament : seul un article VALIDÉ par un pharmacien peut être demandé.
        raise Conflict("Cet article n'est pas (ou plus) disponible.")
    if res["donor_id"] == str(beneficiary.id):
        raise ValidationError({"resource_id": "Vous ne pouvez pas demander votre propre don."})
    if res["requires_prescription"] and not data.get("prescription_attested"):
        raise ValidationError({"prescription_attested":
                               "Ce médicament nécessite une ordonnance : vous devez attester en disposer "
                               "et la présenter lors de la remise."})

    now = utcnow_ms()
    req_id = uuid.uuid4()
    donor_id = uuid.UUID(res["donor_id"])
    message = (data.get("message") or "").strip() or None
    req = DonationRequest.create(
        id=req_id, resource_type=rtype, resource_id=rid, resource_name=res["name"],
        governorate=res["governorate"], donor_id=donor_id, beneficiary_id=beneficiary.id,
        status=Status.EN_ATTENTE, message=message,
        requires_prescription=res["requires_prescription"],
        prescription_attested=bool(data.get("prescription_attested")),
        donor_name=_display_name(donor_id), beneficiary_name=_display_name(beneficiary.id),
        resource_photo=res.get("photo_url"),
        created_at=now, updated_at=now,
    )
    RequestByBeneficiary.create(beneficiary_id=beneficiary.id, created_at=now, id=req_id)
    RequestByDonor.create(donor_id=donor_id, created_at=now, id=req_id)
    RequestByResource.create(resource_id=rid, created_at=now, id=req_id)
    RequestByQueue.create(queue=_queue(rtype, Status.EN_ATTENTE), created_at=now, id=req_id)
    _publish("request.created", beneficiary, req)
    # Équipement : le message de la demande ouvre directement la conversation avec le donateur.
    if message and messaging_state(req)[0]:
        _store_message(req, beneficiary.id, message, notify=False)
    return req, True


def _ensure_decider(user, req):
    if not can_decide(user, req):
        raise PermissionDenied("Seul le donateur de l'article peut accepter ou refuser cette demande.")


def approve(user, request_id, note: str | None) -> DonationRequest:
    req = get(request_id)
    _ensure_decider(user, req)
    if req.status != Status.EN_ATTENTE:
        raise Conflict(f"Action impossible : la demande est au statut {req.status}.")

    resource(req.resource_type, req.resource_id, "reserve")   # garantit l'unicité
    try:
        req = _transition(req, {Status.EN_ATTENTE}, Status.APPROUVEE,
                          decided_by=user.id, decided_at=utcnow_ms(), decision_reason=note or None)
    except Conflict:
        resource(req.resource_type, req.resource_id, "release")
        raise
    _publish("request.approved", user, req)

    for row in RequestByResource.objects(resource_id=req.resource_id):
        if row.id == req.id:
            continue
        other = DonationRequest.objects(id=row.id).first()
        if other and other.status == Status.EN_ATTENTE:
            try:
                other = _transition(other, {Status.EN_ATTENTE}, Status.REFUSEE, decided_by=user.id,
                                    decided_at=utcnow_ms(), decision_reason=AUTO_REJECT_REASON)
                _publish("request.rejected", user, other, automatic=True)
            except Conflict:
                pass
    return req


def reject(user, request_id, reason: str) -> DonationRequest:
    req = get(request_id)
    _ensure_decider(user, req)
    req = _transition(req, {Status.EN_ATTENTE}, Status.REFUSEE,
                      decided_by=user.id, decided_at=utcnow_ms(), decision_reason=reason)
    _publish("request.rejected", user, req)
    return req


def cancel(user, request_id, reason: str | None) -> DonationRequest:
    req = get(request_id)
    if req.beneficiary_id != user.id:
        raise PermissionDenied("Seul le bénéficiaire peut annuler sa demande.")
    previous = req.status
    req = _transition(req, set(Status.ACTIVE), Status.ANNULEE,
                      cancelled_at=utcnow_ms(), cancel_reason=reason or None)
    if previous == Status.APPROUVEE:
        resource(req.resource_type, req.resource_id, "release")
    _publish("request.cancelled", user, req, previous_status=previous)
    return req


def complete(user, request_id) -> DonationRequest:
    req = get(request_id)
    if user.id not in (req.donor_id, req.beneficiary_id):
        raise PermissionDenied("Seuls le donateur et le bénéficiaire confirment la remise.")
    if req.status != Status.APPROUVEE:
        raise Conflict(f"Action impossible : la demande est au statut {req.status}.")
    # 1. D'abord la demande (transaction légère IF status = 'APPROUVEE') : si le bénéficiaire
    #    annule au même moment, une seule des deux actions gagne, et l'article n'a pas encore bougé.
    req = _transition(req, {Status.APPROUVEE}, Status.REMISE_CONFIRMEE,
                      completed_by=user.id, completed_at=utcnow_ms())
    # 2. Puis l'article (RESERVE → REMIS) dans son service. En cas d'échec, compensation :
    #    la demande revient à APPROUVEE, l'utilisateur peut réessayer, aucun état incohérent ne reste.
    try:
        resource(req.resource_type, req.resource_id, "handover")
    except Exception:
        try:
            _transition(req, {Status.REMISE_CONFIRMEE}, Status.APPROUVEE, completed_by=None, completed_at=None)
        except Exception:  # noqa: BLE001 - à corriger à la main : on le signale dans les journaux
            logger.exception("Compensation impossible pour la demande %s (REMISE_CONFIRMEE, article non remis)", req.id)
        raise
    _publish("request.completed", user, req)
    return req


# ------------------------------------------------------------------ messagerie

MAX_MESSAGE = 2000


def messaging_state(req) -> tuple[bool, str | None]:
    """La conversation est-elle ouverte ? Sinon, pourquoi.

    Ouverte dès la demande : l'article a déjà été vérifié par un pharmacien
    (seuls les articles approuvés et disponibles peuvent être demandés).
    """
    if req.status in (Status.REFUSEE, Status.ANNULEE):
        return False, "Cette demande est clôturée : la conversation est en lecture seule."
    if req.status == Status.REMISE_CONFIRMEE:
        return False, "La remise a été confirmée : la conversation est archivée."
    return True, None


def get_conversation(user, conversation_id) -> DonationRequest:
    """Seuls le donateur et le bénéficiaire concernés accèdent à la conversation (sinon 404)."""
    req = DonationRequest.objects(id=conversation_id).first()
    if req is None or user.id not in (req.donor_id, req.beneficiary_id):
        raise NotFound("Conversation introuvable.")
    return req


def _counter(user_id, conversation_id, delta: int) -> None:
    # Les colonnes counter ne s'écrivent que par incrément : requête CQL directe.
    from django.conf import settings
    op = "+" if delta >= 0 else "-"
    connection.execute(
        f"UPDATE {settings.CASSANDRA_KEYSPACE}.conversation_unread SET unread = unread {op} %s "
        "WHERE user_id = %s AND conversation_id = %s",
        (abs(delta), user_id, conversation_id),
    )


def _store_message(req, sender_id, body: str, notify: bool = True) -> Message:
    now = utcnow_ms()
    msg = Message.create(conversation_id=req.id, message_id=uuid.uuid1(), sender_id=sender_id,
                         body=body, created_at=now)
    ConversationLast.create(conversation_id=req.id, last_message_at=now, last_sender_id=sender_id,
                            preview=body[:140])
    ConversationRead.create(conversation_id=req.id, user_id=sender_id, last_read_at=now)
    recipient = req.donor_id if sender_id == req.beneficiary_id else req.beneficiary_id
    _counter(recipient, req.id, 1)
    if notify:
        # Aucun contenu de message dans l'événement : seulement les identifiants.
        publish_event(
            "message.sent", actor_id=sender_id,
            actor_roles=("DONOR",) if sender_id == req.donor_id else ("BENEFICIARY",),
            resource_type="request", resource_id=req.id,
            data={"recipient_id": str(recipient), "resource_type": req.resource_type},
        )
    return msg


def send_message(user, conversation_id, body: str) -> Message:
    req = get_conversation(user, conversation_id)
    is_open, reason = messaging_state(req)
    if not is_open:
        raise Conflict(reason)
    body = (body or "").strip()
    if not body:
        raise ValidationError({"body": "Le message est vide."})
    if len(body) > MAX_MESSAGE:
        raise ValidationError({"body": f"{MAX_MESSAGE} caractères maximum."})
    return _store_message(req, user.id, body)


def read_messages(user, conversation_id, after=None) -> tuple[DonationRequest, list, object]:
    """Messages (éventuellement après un id), marque la conversation comme lue."""
    req = get_conversation(user, conversation_id)
    query = Message.objects(conversation_id=req.id)
    if after:
        query = query.filter(message_id__gt=after)
    messages = list(query.limit(500))
    ConversationRead.create(conversation_id=req.id, user_id=user.id, last_read_at=utcnow_ms())
    row = ConversationUnread.objects(user_id=user.id, conversation_id=req.id).first()
    if row and row.unread:
        _counter(user.id, req.id, -row.unread)
    other = req.donor_id if user.id == req.beneficiary_id else req.beneficiary_id
    other_read = ConversationRead.objects(conversation_id=req.id, user_id=other).first()
    return req, messages, (other_read.last_read_at if other_read else None)


def conversations_of(user) -> list[dict]:
    ids = set()
    if user.has_role("BENEFICIARY"):
        ids |= {r.id for r in RequestByBeneficiary.objects(beneficiary_id=user.id).limit(300)}
    if user.has_role(DONOR):
        ids |= {r.id for r in RequestByDonor.objects(donor_id=user.id).limit(300)}
    reqs = _load(ids)
    lasts = {}
    id_list = [r.id for r in reqs]
    for i in range(0, len(id_list), 100):
        for row in ConversationLast.objects(conversation_id__in=id_list[i:i + 100]):
            lasts[row.conversation_id] = row
    unread = {r.conversation_id: r.unread for r in ConversationUnread.objects(user_id=user.id)}
    items = [{"request": r, "last": lasts.get(r.id), "unread": max(unread.get(r.id, 0) or 0, 0)} for r in reqs]
    items.sort(key=lambda i: i["last"].last_message_at if i["last"] else i["request"].updated_at, reverse=True)
    return items


def unread_total(user) -> int:
    return sum(max(r.unread or 0, 0) for r in ConversationUnread.objects(user_id=user.id))


# ------------------------------------------------------------------ listes

def of_beneficiary(user_id):
    return _load(r.id for r in RequestByBeneficiary.objects(beneficiary_id=user_id).limit(300))


def of_donor(user_id):
    return _load(r.id for r in RequestByDonor.objects(donor_id=user_id).limit(300))


def queue(resource_type: str, status: str):
    return _load(r.id for r in RequestByQueue.objects(queue=_queue(resource_type, status)).limit(300))
