"""Configuration Django de notification-service."""
from pathlib import Path

from medshare_common.env import env, env_list, load_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR)

from medshare_common.django_base import *  # noqa: E402,F401,F403 - après load_env

SERVICE_NAME = "notification-service"
CASSANDRA_KEYSPACE = "medshare_notifications"

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-notification-service-key")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,notification-service")

INSTALLED_APPS = [
    "rest_framework",
    "notifications",
]

NOTIFICATION_QUEUE = env("NOTIFICATION_QUEUE", "notification-service.events")
