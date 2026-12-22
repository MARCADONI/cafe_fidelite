#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

DC=(docker compose -f docker-compose.yml -f compose.prod.yaml)

umask 077

BACKUP_DIR="$HOME/backups"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

BACKUP_FILE="$BACKUP_DIR/cafe_fidelite_$(date +%Y%m%d_%H%M%S).dump"

echo "=== Sauvegarde PostgreSQL ==="

"${DC[@]}" exec -T db sh -c \
    'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
    > "$BACKUP_FILE.tmp"

"${DC[@]}" exec -T db pg_restore --list \
    < "$BACKUP_FILE.tmp" > /dev/null

mv "$BACKUP_FILE.tmp" "$BACKUP_FILE"

echo "Sauvegarde terminee."

ls -lh "$BACKUP_FILE"
