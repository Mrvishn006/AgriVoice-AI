#!/bin/sh
set -u

TARGET_URL="${HEALTH_URL:-http://backend:8000/health/ready}"
INTERVAL_SECONDS="${HEALTH_INTERVAL_SECONDS:-60}"

while true; do
  code="$(curl -sS -o /tmp/health.json -w "%{http_code}" "${TARGET_URL}" || echo "000")"
  if [ "${code}" = "200" ]; then
    echo "[$(date -u +%FT%TZ)] HEALTH OK (${code}): $(cat /tmp/health.json)"
  else
    echo "[$(date -u +%FT%TZ)] ALERT HEALTH DEGRADED (${code}): $(cat /tmp/health.json 2>/dev/null || echo 'no response')" >&2
  fi
  sleep "${INTERVAL_SECONDS}"
done
