#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

DC=(docker compose -f docker-compose.yml -f compose.prod.yaml)

echo "=== Verification de l'environnement ==="

if [ ! -f .env ]; then
    echo "Erreur : fichier .env absent."
    exit 1
fi

echo "=== Version a deployer ==="

git log -1 --oneline

echo "=== Verification de Docker Compose ==="

"${DC[@]}" config --quiet

echo "=== Construction et demarrage ==="

"${DC[@]}" up -d --build

echo "=== Verification de la disponibilite ==="

for i in $(seq 1 60); do
    if curl -fsS http://localhost/health/ > /dev/null; then
        "${DC[@]}" ps
        echo "Deploiement termine avec succes."
        exit 0
    fi

    sleep 5
done

echo "Erreur : application indisponible."
"${DC[@]}" ps
exit 1
