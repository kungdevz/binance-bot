# Grid bot image (backtest / live). Build for the target platform, e.g.:
#   podman build --platform linux/arm64 -t binance-grid-bot:local .
FROM docker.io/library/python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
# Optional corporate CA for TLS-intercepting proxies (not stored in the image):
#   podman build --secret id=ca,src=/path/to/ca-bundle.crt ...
RUN --mount=type=secret,id=ca \
    if [ -s /run/secrets/ca ]; then \
      cat /etc/ssl/certs/ca-certificates.crt /run/secrets/ca > /tmp/ca.pem && export PIP_CERT=/tmp/ca.pem; \
    fi; \
    pip install -r requirements.txt && rm -f /tmp/ca.pem

COPY grid_bot ./grid_bot
COPY app_runner.py .

RUN useradd --system --uid 10001 --no-create-home bot && mkdir -p /data && chown bot /data
USER 10001

CMD ["python", "app_runner.py"]
