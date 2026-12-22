# ADR-0027 — Attribution aux achats et traçabilité

## Statut

Accepté

## Contexte

Les promotions doivent agir sur les achats payants sans modifier les autres types de transaction.

## Décision

Les étampes promotionnelles sont attribuées uniquement aux achats payants.

Une utilisation de récompense et une consommation de café prépayée ne reçoivent pas d'étampes promotionnelles.

Chaque achat conserve :

- la promotion retenue;
- le multiplicateur retenu;
- les étampes bonus effectivement attribuées.

Ces valeurs historiques ne doivent pas être recalculées après une modification ou une terminaison de promotion.

## Conséquences

- Le modèle `Achat` doit pouvoir représenter une promotion absente.
- Une annulation doit pouvoir lire les valeurs historiques enregistrées.
- Les tests doivent couvrir les trois types d'achat et les promotions locales/globales.
