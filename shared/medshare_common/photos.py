"""Enregistrement des photos (médicaments, équipements).

L'image est vérifiée, redimensionnée puis ré-encodée en JPEG : cela supprime les
métadonnées (EXIF, position GPS) et neutralise les fichiers piégés.
Nécessite Pillow (installé par les services qui gèrent des photos).
"""
import uuid
from pathlib import Path

from django.conf import settings
from rest_framework.exceptions import ValidationError

MAX_SIDE = 1600
MAX_BYTES = 5 * 1024 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MEDIA_PATTERN = r"[a-z]+/[0-9a-f]{32}\.jpg"


def save_photo(uploaded, subdir: str) -> str:
    from PIL import Image, ImageOps, UnidentifiedImageError

    if uploaded.size > MAX_BYTES:
        raise ValidationError({"photo": "La photo dépasse 5 Mo."})
    try:
        image = Image.open(uploaded)
        image.verify()
        uploaded.seek(0)
        image = Image.open(uploaded)
        if image.format not in ALLOWED_FORMATS:
            raise ValidationError({"photo": "Formats acceptés : JPEG, PNG, WEBP."})
        image = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise ValidationError({"photo": "Le fichier n'est pas une image valide."})

    image.thumbnail((MAX_SIDE, MAX_SIDE))
    relative = f"{subdir}/{uuid.uuid4().hex}.jpg"
    target = Path(settings.MEDIA_ROOT) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "JPEG", quality=85, optimize=True)
    return relative


def delete_photo(relative: str) -> None:
    if relative:
        (Path(settings.MEDIA_ROOT) / relative).unlink(missing_ok=True)


def photo_url(relative: str) -> str | None:
    """URL relative : servie via la passerelle (proxy Vite en dev, Nginx en prod)."""
    return f"{settings.MEDIA_URL}{relative}" if relative else None


# ------------------------------------------------------------------ plusieurs photos

MAX_PHOTOS = 6


def extract_photos(request, *, existing: int = 0, required: bool = True) -> list:
    """Récupère les fichiers envoyés (champ « photos » répété, ou « photo » historique)."""
    files = request.FILES.getlist("photos") + request.FILES.getlist("photo")
    if required and not files and existing == 0:
        raise ValidationError({"photos": "Ajoutez au moins une photo."})
    if existing + len(files) > MAX_PHOTOS:
        raise ValidationError({"photos": f"{MAX_PHOTOS} photos maximum par article."})
    return files


def save_photos(files, subdir: str) -> list[str]:
    """Enregistre toutes les photos ou aucune (nettoyage si l'une est invalide)."""
    saved = []
    try:
        for index, uploaded in enumerate(files, start=1):
            try:
                saved.append(save_photo(uploaded, subdir))
            except ValidationError as exc:
                detail = exc.detail.get("photo") if isinstance(exc.detail, dict) else exc.detail
                raise ValidationError({"photos": f"Photo n° {index} ({uploaded.name}) : {detail}"})
    except Exception:
        for relative in saved:
            delete_photo(relative)
        raise
    return saved


def all_photos(obj) -> list[str]:
    """Liste des photos d'un objet (compatibilité : anciens objets à une seule photo)."""
    photos = list(getattr(obj, "photos", None) or [])
    main = getattr(obj, "photo", None)
    if not photos and main:
        photos = [main]
    return photos


def photo_urls(obj) -> list[str]:
    return [photo_url(p) for p in all_photos(obj)]
