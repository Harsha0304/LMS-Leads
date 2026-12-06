#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
mkdir -p "$BACKUP_DIR"

DB_NAME="${POSTGRES_DB:-bizentrix_lms}"
DB_USER="${POSTGRES_USER:-bizentrix}"
OUT_FILE="$BACKUP_DIR/bizentrix_lms_${TIMESTAMP}.sql.gz"

echo "Backing up PostgreSQL database $DB_NAME to $OUT_FILE ..."
docker compose exec -T postgres pg_dump -U "$DB_USER" "$DB_NAME" | gzip > "$OUT_FILE"
echo "Backup complete: $OUT_FILE"
