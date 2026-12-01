# {{name}}: UPS monitoring for NUT servers. GENERATED from https://github.com/{{source_repo}} (tools/nut).
# Multi-arch base: builds on Intel/AMD (x86_64) and ARM64 Synology models alike.
FROM python:3.14-slim

ARG HAVEN_VERSION={{version}}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HAVEN_CONFIG=/config/config.yaml HAVEN_DATA=/data HOME=/tmp \
    HAVEN_VERSION=${HAVEN_VERSION} FORWARDED_ALLOW_IPS=127.0.0.1

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt
COPY app ./app

# Default non-root user for a plain `docker run`. docker-compose.yml starts as root instead so app.privdrop can
# give the mounted config/ and data/ folders to your NAS user before switching to it.
RUN mkdir -p /config /data && chown 1000:1000 /config /data && chmod 700 /config /data
USER 1000:1000

# 1701 = HTTP   1702 = HTTPS (self-signed unless you mount a certificate). docker-compose.yml publishes them as
# {{http_port}} and {{https_port}}.
EXPOSE 1701 1702
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:${HAVEN_PORT:-1701}/api/health', timeout=4)"
CMD ["python", "-m", "app.privdrop"]
