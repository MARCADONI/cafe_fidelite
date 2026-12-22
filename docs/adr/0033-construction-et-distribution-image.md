# ADR-0033 — Construction et distribution de l'image

## Statut

Proposé

## Décision

Une même image de l'application est construite une fois, identifiée par un tag de version, puis distribué aux deux EC2.

Les fichiers statiques sont collectés dans l'image Docker avec `collectstatic` et servis par WhiteNoise.
