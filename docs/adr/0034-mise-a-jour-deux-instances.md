# ADR-0034 — Mise à jour progressive des deux instances

## Statut

Proposé

## Décision

La mise à jour est réalisée instance par instance:

1. arrêter ou retirer une instance du groupe cible;
2. appliquer la nouvelle image;
3. vérifier son healthcheck;
4. la remettre dans l'ALB;
5. répéter sur la seconde instance.

La migration RDS est exécutée une seule fois avant cette séquence.
