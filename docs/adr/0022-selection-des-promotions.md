# ADR-0022 — Sélection et priorité des promotions

## Statut

Accepté

## Contexte

Plusieurs promotions peuvent être applicables à un même achat. Le devoir 5 exige une règle déterministe qui ne rende pas les résultats dépendants de l'ordre des lignes ou du serveur.

## Décision

Les promotions ne se cumulent pas.

La promotion retenue est celle qui attribue le plus d'étampes à l'achat. En cas d'égalité :

1. une promotion locale prévaut sur une promotion globale;
2. si les promotions restantes ont la même portée, un identifiant stable doit départager les promotions.

L'identifiant utilisé pour départager les promotions doit être documenté dans l'implémentation. L'algorithme ne doit pas dépendre d'un ordre SQL implicite ni de la date de chargement de la base.

## Justification

Cette règle évite la double attribution d'étampes entre promotions. Elle donne à une promotion locale une priorité explicite sans supprimer les promotions globales.

## Conséquences

- Une promotion est appliquée au plus une fois par achat.
- La trace de l'achat indique la promotion retenue.
- Une promotion non retenue ne crée aucune étampe ni aucun mouvement.
- Les tests doivent couvrir les égalités locales, globales et inter-promotions.

## Décisions complémentaires

- Les étampes normales et promotionnelles remboursent une dette existante avant d'alimenter la progression.
- Toutes les étampes bonus utilisées pour rembourser une dette restent comptabilisées dans les statistiques promotionnelles.
- Les étampes restantes après remboursement alimentent la progression normale du client.
- Un identifiant stable déterministe départage les promotions ayant la même portée et le même nombre d'étampes.
