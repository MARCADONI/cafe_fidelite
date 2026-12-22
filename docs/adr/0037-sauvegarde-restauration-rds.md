# ADR-0037 — Sauvegarde et restauration RDS

## Statut

Proposé

## Décision

RDS utilise les sauvegardes automatisées avec une période de rétention.

Une restauration ponctuelle est testée dans une nouvelle instance temporaire, vérifiée puis supprimée dès la validation.
