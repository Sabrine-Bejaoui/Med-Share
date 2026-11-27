"""Configuration Django de auth-service."""
from pathlib import Path

from medshare_common.env import env, env_list, load_env

BASE_DIR = Path(__file__).resolve().parent.parent
load_env(BASE_DIR)

from medshare_common.django_base import *  # noqa: E402,F401,F403 - après load_env

SERVICE_NAME = "auth-service"
CASSANDRA_KEYSPACE = "medshare_auth"

SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-auth-service-key")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,auth-service")

INSTALLED_APPS = [
    "rest_framework",
    "accounts",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
