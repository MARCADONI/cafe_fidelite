#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

DC=(docker compose -f docker-compose.yml -f compose.prod.yaml)

if [ "$#" -ne 1 ]; then
    echo "Usage : bash infra/restore.sh fichier.dump"
    exit 1
fi

BACKUP_FILE="$1"

if [ ! -f "$BACKUP_FILE" ]; then
    echo "Erreur : sauvegarde introuvable."
    exit 1
fi

RESTORE_DB="cafe_fidelite_restore_$(date +%Y%m%d_%H%M%S)"

echo "=== Verification de la sauvegarde ==="

"${DC[@]}" exec -T db pg_restore --list \
    < "$BACKUP_FILE" > /dev/null

echo "=== Creation de la base de restauration ==="

"${DC[@]}" exec -T db sh -c '
    createdb -U "$POSTGRES_USER" "$1"
' sh "$RESTORE_DB"

echo "=== Restauration ==="

"${DC[@]}" exec -T db sh -c '
    pg_restore \
        --exit-on-error \
        --no-owner \
        --no-privileges \
        -U "$POSTGRES_USER" \
        -d "$1"
' sh "$RESTORE_DB" < "$BACKUP_FILE"

echo "=== Verification des tables ==="

"${DC[@]}" exec -T db sh -c '
    psql -U "$POSTGRES_USER" -d "$1" -c "\dt"
' sh "$RESTORE_DB"

echo "Restauration terminee : $RESTORE_DB"
