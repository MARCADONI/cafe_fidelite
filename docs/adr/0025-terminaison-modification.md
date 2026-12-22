# ADR-0025 — Modification et terminaison anticipée

## Statut

Accepté

## Contexte

Le patron doit pouvoir arrêter une promotion avant sa date de fin et modifier une promotion active.

## Décision

Une promotion peut être terminée avant sa date de fin. La terminaison prend effet pour les achats futurs.

Toute modification d'une promotion active est limitée aux effets futurs. Les champs nécessaires à son historique peuvent être conservés même après la modification.

La modification doit éviter les modifications ambiguës ou silencieuses des achats déjà réalisés.

## Conséquences

- Il faut conserver un état actif, une date de terminaison et les valeurs historiques utilisées par les achats.
- Les annulations restent applicables selon les effets enregistrés à l'origine.
- Les tests doivent vérifier qu'une terminaison empêche les achats futurs tout en conservant les anciens achats.

## Décisions complémentaires

- Une promotion terminée est conservée dans la base de données.
- Elle ne doit jamais être supprimée automatiquement lors de sa terminaison.
- La terminaison peut être anticipée et son état doit être vérifié avant toute sélection.
