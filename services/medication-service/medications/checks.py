"""Aides à la vérification pour le pharmacien.

IMPORTANT : ces alertes sont des SIGNAUX, jamais des décisions. Elles ne modifient
aucun statut. Seul un pharmacien actif valide ou refuse un médicament.

La liste de substances ci-dessous est INDICATIVE et incomplète : elle doit être
revue par le pharmacien référent au regard des tableaux en vigueur en Tunisie.
"""
import unicodedata
from datetime import date, timedelta

from django.conf import settings

CONTROLLED_SUBSTANCE_HINTS = (
    "morphine", "fentanyl", "methadone", "buprenorphine", "oxycodone", "codeine",
    "tramadol", "pethidine", "ketamine", "methylphenidate",
    "alprazolam", "bromazepam", "clonazepam", "diazepam", "lorazepam", "oxazepam",
    "prazepam", "clorazepate", "flunitrazepam", "zolpidem", "zopiclone",
    "phenobarbital", "pregabaline", "trihexyphenidyle",
)


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def to_date(value) -> date | None:
    """Convertit une date Cassandra (cassandra.util.Date) ou datetime en datetime.date."""
    if value is None or (isinstance(value, date) and not hasattr(value, "hour")):
        return value
    return value.date()


def compute_alerts(med, today: date | None = None) -> list[dict]:
    today = today or date.today()
    alerts = []

    expiry = to_date(med.expiry_date)
    if expiry <= today + timedelta(days=settings.MEDICATION_NEAR_EXPIRY_DAYS):
        alerts.append({
            "code": "PEREMPTION_PROCHE", "level": "warning",
            "message": f"Péremption le {expiry:%d/%m/%Y} : vérifier qu'elle laisse le temps d'un traitement.",
        })

    haystack = f"{_normalize(med.name)} {_normalize(med.dci)}"
    hits = [s for s in CONTROLLED_SUBSTANCE_HINTS if s in haystack]
    if hits:
        alerts.append({
            "code": "SUBSTANCE_CONTROLEE_POSSIBLE", "level": "danger",
            "message": f"Substance possiblement classée (stupéfiant/psychotrope) : {', '.join(hits)}. Vérifier le tableau.",
        })

    if med.form == "INJECTABLE":
        alerts.append({
            "code": "FORME_INJECTABLE", "level": "warning",
            "message": "Forme injectable : vérifier l'usage hospitalier et la chaîne du froid.",
        })

    if med.quantity and med.quantity > 10:
        alerts.append({
            "code": "QUANTITE_IMPORTANTE", "level": "info",
            "message": f"{med.quantity} boîtes : vérifier la provenance.",
        })
    return alerts
