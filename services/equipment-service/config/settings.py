"""Configuration Django de equipment-service."""
from pathlib import Path

from medshare_common.env import env, env_list, load_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR)

from medshare_common.django_base import *  # noqa: E402,F401,F403 - après load_env
from medshare_common.django_base import REST_FRAMEWORK  # noqa: E402

SERVICE_NAME = "equipment-service"
CASSANDRA_KEYSPACE = "medshare_equipment"

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-equipment-service-key")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,equipment-service")

INSTALLED_APPS = [
    "rest_framework",
    "equipment",
]

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
}

MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/api/equipment/media/"
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024
