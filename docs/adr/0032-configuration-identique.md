# ADR-0032 — Configuration identique des instances

## Statut

Proposé

## Décision

Les deux instances utilisent la même image Docker, la même clé secrète Django, les mêmes paramètres de production et la même URL RDS.

Les secrets sont injectés hors Git sur chaque instance. Les fichiers sont vérifiés avant chaque mise à jour.
