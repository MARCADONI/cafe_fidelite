# ADR-0035 — Sessions partagées

## Statut

Proposé

## Décision

Django utilise les sessions stockées dans la base RDS partagée.

Les deux instances utilisent la même `SECRET_KEY` et les paramètres communs ALLOWED_HOSTS/CSRF.

Les caches locaux ne sont utilisés pour aucune donnée métier nécessitant une cohérence entre instances.
