#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

echo "Sauvegarde recommandée avant migration."
echo "Exécution des migrations Django..."

docker compose -f compose.v5.yaml run --rm \
  --no-deps \
  --entrypoint python app manage.py migrate --noinput
