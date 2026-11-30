# ADR-0020 — Sauvegarde et restauration PostgreSQL

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

La persistance des données dans un volume Docker ne constitue pas à elle seule une stratégie de sauvegarde.

Le devoir 4 exige une sauvegarde réelle et une restauration en dehors de la base de production.

## Options envisagées

- Copier directement le volume PostgreSQL.
- Utiliser des snapshots EBS.
- Utiliser pg_dump et pg_restore.

## Décision

Utiliser pg_dump au format personnalisé pour sauvegarder la base PostgreSQL.

Utiliser pg_restore pour restaurer la sauvegarde dans une base distincte de la base de production.

Automatiser ces opérations avec des scripts Bash.

## Justification

Les outils natifs PostgreSQL permettent de produire une sauvegarde logique et de tester sa restauration sans remplacer les données actives.

## Conséquences positives

- Sauvegardes reproductibles.
- Restauration indépendante de la base active.
- Absence de service AWS supplémentaire.
- Possibilité de comparer les données restaurées.

## Conséquences négatives

- Consommation d'espace disque.
- Absence de protection contre la perte complète du serveur si aucune copie externe n'existe.
- Une comparaison du nombre d'enregistrements ne garantit pas l'intégrité de toutes les valeurs.

## Validation

Créer une sauvegarde de production, la restaurer dans une base distincte, vérifier les tables et comparer les nombres d'enregistrements.