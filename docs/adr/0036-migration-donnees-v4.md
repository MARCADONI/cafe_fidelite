# ADR-0036 — Migration des données V4 vers RDS

## Statut

Proposé

## Décision

Les données V4 sont sauvegardées, transférées vers RDS et vérifiées avec `balances` avant/après.

Les migrations Django sont exécutées une seule fois sur RDS.

Les soldes, identifiants, relations et transactions historiques doivent conserver leur intégrité.
