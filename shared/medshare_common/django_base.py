"""Réglages Django communs à tous les microservices.

Usage dans config/settings.py d'un service :

    load_env(BASE_DIR)                       # d'abord : charge le .env
    from medshare_common.django_base import *  # puis les réglages communs
"""
from .env import env, env_bool

DEBUG = env_bool("DJANGO_DEBUG", False)

# Pas d'ORM Django : les données sont dans Cassandra (cqlengine).
DATABASES = {}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Tunis"
USE_I18N = True
USE_TZ = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["medshare_common.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    # Sans django.contrib.auth : un visiteur anonyme est représenté par None.
    "UNAUTHENTICATED_USER": None,
    "UNAUTHENTICATED_TOKEN": None,
    # Limite par adresse IP sur inscription / connexion / rafraîchissement (anti force brute).
    "DEFAULT_THROTTLE_RATES": {"auth": env("AUTH_RATE_LIMIT", "30/min")},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(asctime)s %(levelname)s %(name)s : %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"cassandra": {"level": "WARNING"}, "pika": {"level": "WARNING"}},
}
