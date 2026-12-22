# ADR-0023 — Types de promotions et périodes

## Statut

Accepté

## Contexte

Le devoir 5 exige des promotions sur période et des promotions récurrentes selon un jour de la semaine.

## Décision

Une promotion sur période possède une date de début et une date de fin inclusives.

Une promotion récurrente possède un jour de la semaine et peut aussi être limitée par une période de validité. Les deux limites sont appliquées inclusivement.

Une promotion est applicable uniquement si toutes ses conditions de portée, de date et de récurrence sont satisfaites.

Les zones temporelles exactes autour des bornes doivent être vérifiées avec le fuseau America/Toronto. Le modèle ne doit pas permettre une période de fin antérieure à sa période de début.

## Conséquences

- Les promotions ne sont pas cumulatibles.
- Une modification future ne doit pas recalculer les achats déjà enregistrés.
- Les tests doivent inclure la date de début, la date de fin, les jours récurrents et les opérations au voisinage des bornes.

## Décisions complémentaires

- Une promotion temporaire doit avoir une date de fin obligatoire.
- Une promotion récurrente peut avoir une date de fin facultative.
- Une promotion récurrente doit avoir un jour de la semaine obligatoire.
