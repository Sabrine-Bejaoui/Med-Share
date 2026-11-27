"""Politique de mots de passe MedShare (messages en français).

S'appuie sur les validateurs de Django (longueur, mots de passe courants,
uniquement numérique) configurés dans AUTH_PASSWORD_VALIDATORS.
"""
from django.contrib.auth.password_validation import validate_password as django_validate
from django.core.exceptions import ValidationError

MAX_LENGTH = 128
MESSAGES = {
    "password_too_short": "Le mot de passe doit contenir au moins 8 caractères.",
    "password_too_common": "Ce mot de passe est trop courant.",
    "password_entirely_numeric": "Le mot de passe ne peut pas être uniquement composé de chiffres.",
    "password_too_similar": "Le mot de passe ressemble trop à vos informations personnelles.",
}


def password_errors(password: str) -> list[str]:
    """Retourne la liste des règles non respectées (vide si le mot de passe est valide)."""
    if len(password) > MAX_LENGTH:
        return [f"Le mot de passe ne peut pas dépasser {MAX_LENGTH} caractères."]
    try:
        django_validate(password)
    except ValidationError as exc:
        return [MESSAGES.get(err.code, err.messages[0]) for err in exc.error_list]
    return []
