"""Configuration Django de medication-service."""
from pathlib import Path

from medshare_common.env import env, env_int, env_list, load_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR)

from medshare_common.django_base import *  # noqa: E402,F401,F403 - après load_env
from medshare_common.django_base import REST_FRAMEWORK  # noqa: E402

SERVICE_NAME = "medication-service"
CASSANDRA_KEYSPACE = "medshare_medications"

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-medication-service-key")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,medication-service")

INSTALLED_APPS = [
    "rest_framework",
    "medications",
]

# Le dépôt d'un médicament se fait en multipart (photo).
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
}

# Photos des boîtes (en production : stockage objet / volume servi par Nginx)
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/api/medications/media/"
PHOTO_MAX_BYTES = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = PHOTO_MAX_BYTES + 1024 * 1024

# --- Règles de redistribution (configurables) ---
# Durée minimale avant péremption pour accepter un dépôt.
MEDICATION_MIN_SHELF_LIFE_DAYS = env_int("MEDICATION_MIN_SHELF_LIFE_DAYS", 90)
# En dessous de ce délai, une alerte « péremption proche » est montrée au pharmacien.
MEDICATION_NEAR_EXPIRY_DAYS = env_int("MEDICATION_NEAR_EXPIRY_DAYS", 180)
