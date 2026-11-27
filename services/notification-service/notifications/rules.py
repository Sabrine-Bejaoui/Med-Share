"""Règles « événement → notifications ».

Les événements RabbitMQ ne contiennent que des identifiants : les noms d'articles,
destinataires et motifs sont relus auprès des services propriétaires (REST interne).
Aucun contenu de message ni donnée de santé n'est copié dans les notifications.
"""
import logging

from medshare_common import internal

logger = logging.getLogger(__name__)


def _get(service_env: str, path: str) -> dict:
    try:
        return internal.call(service_env, path)
    except internal.InternalError:
        return {}


def medication(mid):
    return _get("MEDICATION_SERVICE_URL", f"/api/medications/internal/{mid}/")


def equipment(eid):
    return _get("EQUIPMENT_SERVICE_URL", f"/api/equipment/internal/{eid}/")


def request_info(rid):
    return _get("REQUEST_SERVICE_URL", f"/api/requests/internal/{rid}/")


def active_ids(role: str) -> list[str]:
    return _get("AUTH_SERVICE_URL", f"/api/auth/internal/users/?role={role}").get("ids", [])


def notif(user_id, type_, title, body="", link=""):
    return {"user_id": user_id, "type": type_, "title": title, "body": body, "link": link}


def build(event: dict) -> list[dict]:
    """Retourne la liste des notifications à créer pour un événement."""
    etype = event.get("type", "")
    rid = (event.get("resource") or {}).get("id")
    actor = (event.get("actor") or {}).get("id")
    data = event.get("data") or {}

    # ---------------------------------------------------------------- médicaments
    if etype == "medication.submitted":
        m = medication(rid)
        return [notif(p, etype, "Nouveau médicament à vérifier",
                      f"{m.get('name', 'Un médicament')} — {m.get('governorate', '')}", "/pharmacien/verification")
                for p in active_ids("PHARMACIST")]
    if etype == "medication.validated":
        m = medication(rid)
        return [notif(m.get("donor_id"), etype, "Votre médicament a été validé ✅",
                      f"{m.get('name', 'Votre médicament')} est maintenant publié dans le catalogue.", f"/medicaments/{rid}")]
    if etype == "medication.rejected":
        m = medication(rid)
        return [notif(m.get("donor_id"), etype, "Votre médicament a été refusé",
                      m.get("rejection_reason") or "Consultez le motif du refus.", f"/medicaments/{rid}")]
    if etype == "medication.expired":
        m = medication(rid)
        return [notif(m.get("donor_id"), etype, "Médicament périmé",
                      f"{m.get('name', 'Votre médicament')} a atteint sa date de péremption et a été retiré.", f"/medicaments/{rid}")]

    # ---------------------------------------------------------------- équipements
    if etype == "equipment.removed":
        e = equipment(rid)
        return [notif(e.get("donor_id"), etype, "Votre annonce a été retirée",
                      e.get("removed_reason") or "Retirée par l'administrateur.", f"/equipements/{rid}")]

    # ---------------------------------------------------------------- demandes
    if etype.startswith("request.") or etype == "message.sent":
        r = request_info(rid)
        if not r:
            return []
        name = r.get("resource_name", "un article")
        link = f"/messages/{rid}"
        # Les demandes concernent uniquement le donateur et le bénéficiaire (jamais le pharmacien).
        if etype == "request.created":
            return [notif(r["donor_id"], etype, "Nouvelle demande pour votre don",
                          f"Un bénéficiaire souhaite obtenir « {name} ». Répondez-lui dans la conversation.", link)]
        if etype == "request.approved":
            return [notif(r["beneficiary_id"], etype, "Votre demande a été acceptée 🎉",
                          f"Le donateur vous réserve « {name} ». Organisez la remise dans la conversation.", link)]
        if etype == "request.rejected":
            body = "L'article a été attribué à une autre demande." if data.get("automatic") else (r.get("decision_reason") or "")
            return [notif(r["beneficiary_id"], etype, "Votre demande a été refusée", f"« {name} » — {body}".strip(" —"), link)]
        if etype == "request.cancelled":
            return [notif(r["donor_id"], etype, "Demande annulée", f"Le bénéficiaire a annulé sa demande pour « {name} ».", link)]
        if etype == "request.completed":
            other = r["beneficiary_id"] if actor == r["donor_id"] else r["donor_id"]
            return [notif(other, etype, "Remise confirmée", f"La remise de « {name} » est confirmée. Merci !", link)]
        if etype == "message.sent":
            return [notif(data.get("recipient_id"), etype, "Nouveau message",
                          f"À propos de « {name} ».", link)]
        return []

    # ---------------------------------------------------------------- comptes
    if etype == "user.pharmacist_activated":
        return [notif(rid, etype, "Votre compte pharmacien est activé",
                      "Vous pouvez maintenant vérifier les médicaments et décider des demandes.", "/pharmacien/verification")]
    if etype == "user.password_changed":
        return [notif(rid, etype, "Mot de passe modifié",
                      "Si vous n'êtes pas à l'origine de ce changement, contactez l'administrateur.", "/profil")]
    return []
