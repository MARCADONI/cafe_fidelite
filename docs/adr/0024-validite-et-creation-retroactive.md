# ADR-0024 — Validité des promotions et création rétroactive

## Statut

Accepté

## Contexte

Une promotion doit être créée, modifiée ou terminée sans effet rétroactif sur les transactions existantes.

## Décision

Les créations rétroactives sont interdites. Une promotion créée après le début de sa validité ne peut pas être datée dans le passé.

Une promotion active peut être modifiée, mais uniquement pour les achats futurs.

Une promotion peut être terminée avant sa date de fin.

Une modification ou une terminaison ne modifie pas les achats déjà enregistrés. Ils utilisent les valeurs historiques conservées dans leurs traces.

## Conséquences

- La validation doit interdire une date de début antérieure au moment de création.
- Les achats passés restent inchangés.
- Une promotion modifiée peut avoir un comportement différent pour les prochains achats.
- Les tests doivent prouver qu'une modification active ne recalcule aucun historique.

## Décisions complémentaires

- Les créations rétroactives sont refusées par validation du modèle et du service.
- Les heures du fuseau America/Toronto déterminent si une création ou une période est rétroactive.
