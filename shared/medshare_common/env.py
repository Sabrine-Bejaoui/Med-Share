"""Lecture des variables d'environnement (fichier .env à la racine du projet)."""
import os
from pathlib import Path

from dotenv import load_dotenv


def load_env(start: Path) -> None:
    """Charge le premier fichier .env trouvé en remontant depuis `start`.

    Les variables déjà définies dans l'environnement (ex. Docker) sont prioritaires.
    """
    for folder in [start, *start.parents]:
        candidate = folder / ".env"
        if candidate.is_file():
            load_dotenv(candidate, override=False)
            return


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(f"La variable d'environnement {name} est obligatoire.")
    return value


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return int(value) if value else default


def env_list(name: str, default: str = "") -> list[str]:
    value = os.environ.get(name, default)
    return [item.strip() for item in value.split(",") if item.strip()]
