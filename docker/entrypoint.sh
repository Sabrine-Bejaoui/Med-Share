#!/bin/sh
# Démarrage d'un microservice : création des tables, compte admin (auth-service), puis la commande.
set -e

if [ "${SKIP_INIT:-0}" != "1" ]; then
  python manage.py init_cassandra
fi

if [ "${MEDSHARE_CREATE_ADMIN:-0}" = "1" ] && [ -n "${MEDSHARE_ADMIN_PASSWORD}" ]; then
  python manage.py create_admin
fi

exec "$@"
