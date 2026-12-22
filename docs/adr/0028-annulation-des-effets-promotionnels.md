# ADR-0028 — Annulation des effets promotionnels

## Statut

Accepté

## Contexte

Une annulation doit inverser tous les effets historiques d'un achat promotionnel sans effacer la transaction.

## Décision

Une annulation inverse les effets enregistrés pour l'achat, en réutilisant le mécanisme actuel de dette d'étampes.

Si une récompense générée est encore disponible, elle peut être retirée avec la conversion historique correspondante.

Si une récompense a déjà été utilisée, la consommation reste dans l'historique et l'annulation crée ou augmente la dette d'étampes selon les effets de l'achat.

Les bonus enregistrés sur l'achat doivent être inversés ou comptabilisés dans le mécanisme existant plutôt que recalculés à partir de la promotion courante.

## Conséquences

- Il faut conserver le nombre d'étampes normales, bonus et récompenses générées.
- Le mécanisme d'annulation doit rester atomique.
- Les tests doivent couvrir les annulations simples, les récompenses disponibles et les récompenses déjà consommées.

## Décisions complémentaires

- L'annulation inverse uniquement les effets historiques réels enregistrés dans l'achat.
- Elle ne recherche pas et ne recalcule pas la promotion applicable au moment de l'annulation.
- Une récompense déjà consommée reste une consommation historique et est compensée avec le mécanisme de dette existant.
