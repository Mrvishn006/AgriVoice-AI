#!/bin/sh
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/agrivoice_${MYSQL_DATABASE}_${TIMESTAMP}.sql.gz"

mkdir -p "${BACKUP_DIR}"
echo "[$(date -u +%FT%TZ)] Starting MySQL backup -> ${OUT_FILE}"

mysqldump \
  --host="${MYSQL_HOST:-mysql}" \
  --port="${MYSQL_PORT:-3306}" \
  --user="${MYSQL_USER}" \
  --password="${MYSQL_PASSWORD}" \
  --single-transaction \
  --routines \
  --triggers \
  --databases "${MYSQL_DATABASE}" | gzip -9 > "${OUT_FILE}"

if [ ! -s "${OUT_FILE}" ]; then
  echo "[$(date -u +%FT%TZ)] ERROR: Backup file is empty!" >&2
  exit 1
fi

find "${BACKUP_DIR}" -type f -name "agrivoice_*.sql.gz" -mtime +"${RETENTION_DAYS}" -delete || true
echo "[$(date -u +%FT%TZ)] Backup complete ($(wc -c < "${OUT_FILE}") bytes)."
