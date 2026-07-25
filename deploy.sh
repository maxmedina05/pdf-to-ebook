#!/usr/bin/env bash
set -euo pipefail

# Deploy / update pdf-to-ebook on the raspberry pi.
# Idempotent: first run deploys, later runs update. Re-run any time.
#
# Config comes from .env (git-ignored). Copy .env.example to .env first.

cd "$(dirname "$0")"

# ── load config ────────────────────────────────────────────────────────────
if [[ ! -f .env ]]; then
  echo "✗ No .env found. Copy .env.example to .env and fill it in." >&2
  exit 1
fi
set -a; source .env; set +a

: "${DEPLOY_HOST:?Set DEPLOY_HOST in .env}"
: "${DEPLOY_DIR:?Set DEPLOY_DIR in .env}"

# ── sync source to pi ──────────────────────────────────────────────────────
# Ship only what the image build needs. Data, build artifacts and secrets
# stay local. .env is sent so compose can read LAN_BIND_IP on the pi.
echo "→ Syncing to ${DEPLOY_HOST}:${DEPLOY_DIR}..."
# Create the dir owned by our user if it doesn't exist or isn't writable.
# -t gives a TTY so sudo can prompt for your password. Skips sudo if already ours.
ssh -t "${DEPLOY_HOST}" "test -w ${DEPLOY_DIR} || sudo install -d -o \$(id -un) -g \$(id -gn) ${DEPLOY_DIR}"
rsync -az --delete \
  --exclude='.git/' \
  --exclude='.claude/' \
  --exclude='data/' \
  --exclude='output/' \
  --exclude='books/' \
  --exclude='.venv/' \
  --exclude='__pycache__/' \
  --exclude='*.pyc' \
  --exclude='web-ui/node_modules/' \
  --exclude='web-ui/dist/' \
  Dockerfile \
  docker-compose.yml \
  requirements.txt \
  .env \
  server \
  scripts \
  web-ui \
  "${DEPLOY_HOST}:${DEPLOY_DIR}/"

# ── build + (re)start on the pi ────────────────────────────────────────────
# The container runs as uid 1000 (the 'app' user in the Dockerfile) and writes
# to the ./data bind mount. Ensure it exists owned by 1000 before compose mounts
# it, else docker creates it as root and the app can't write /data/jobs.
ssh -t "${DEPLOY_HOST}" "test -w ${DEPLOY_DIR}/data 2>/dev/null || sudo install -d -o 1000 -g 1000 ${DEPLOY_DIR}/data"

echo "→ Building and starting container..."
ssh "${DEPLOY_HOST}" "cd ${DEPLOY_DIR} && docker compose up -d --build"

# ── optional: expose a clean HTTPS URL over the tailnet ────────────────────
if [[ "${ENABLE_TAILSCALE_SERVE:-false}" == "true" ]]; then
  echo "→ Configuring tailscale serve (https://<device>.<tailnet>.ts.net -> :8002)..."
  ssh "${DEPLOY_HOST}" "sudo tailscale serve --bg --https=443 http://127.0.0.1:8002"
fi

echo "✓ Deployed. Logs: ssh ${DEPLOY_HOST} 'cd ${DEPLOY_DIR} && docker compose logs -f'"
