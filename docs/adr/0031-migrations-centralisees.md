# ADR-0031 — Migrations centralisées

## Statut

Proposé

## Décision

Les conteneurs applicatifs V5 ne lancent pas les migrations automatiquement.

Une seule opération de déploiement exécute `python manage.py migrate --noinput` sur RDS avant la mise à jour des instances.

La configuration V4 conserve son mécanisme historique pour sa compatibilité.
