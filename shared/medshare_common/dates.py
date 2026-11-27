"""Sérialisation des dates pour l'API.

Cassandra renvoie les timestamps en UTC sans fuseau (datetime « naïf »). Sans
le suffixe « Z », le navigateur les interpréterait comme une heure locale
(décalage d'une heure à Tunis).
"""
from datetime import date, datetime


def iso(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat() + ("Z" if value.tzinfo is None else "")
    if isinstance(value, date):
        return value.isoformat()
    if hasattr(value, "date"):  # cassandra.util.Date
        return value.date().isoformat()
    return str(value)
