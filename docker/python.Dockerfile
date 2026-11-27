# Image commune aux 5 microservices Django.
# Construction (depuis la racine) : docker build -f docker/python.Dockerfile --build-arg SERVICE=auth-service .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Pas de compilation Cython du driver Cassandra (installation rapide)
    CASS_DRIVER_NO_CYTHON=1

ARG SERVICE
WORKDIR /app

# 1. Dépendances (couche mise en cache tant que shared/ et requirements.txt ne changent pas)
COPY shared /tmp/shared
COPY services/${SERVICE}/requirements.txt /tmp/requirements.txt
RUN pip install /tmp/shared gunicorn==23.0.0 \
 && grep -v '^-e ' /tmp/requirements.txt > /tmp/req.txt \
 && pip install -r /tmp/req.txt \
 && rm -rf /tmp/shared /tmp/req.txt /tmp/requirements.txt

# 2. Code du service
COPY services/${SERVICE} /app
COPY docker/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh \
 && useradd --create-home --uid 1000 medshare \
 && mkdir -p /app/media && chown -R medshare /app

USER medshare
EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
# Pas de --preload : chaque worker ouvre sa propre connexion Cassandra.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "30", "--access-logfile", "-"]
