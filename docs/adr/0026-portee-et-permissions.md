# ADR-0026 — Portée des promotions et permissions

## Statut

Accepté

## Contexte

Les promotions peuvent être locales à un café ou globales au réseau. Les gérants et propriétaires possèdent des périmètres d'accès différents.

## Décision

Un gérant ne peut créer, consulter, modifier ou terminer que les promotions locales de sa succursale.

Le propriétaire peut créer ou gérer les promotions locales de toute succursale et les promotions globales.

Les contrôles sont effectués côté service et côté vue. L'interface ne constitue pas une autorisation.

## Conséquences

- Les affectations existantes déterminent les succursales locales accessibles au gérant.
- Les promotions globales doivent être conservées séparément des promotions locales.
- Les tests doivent inclure les accès positifs et négatifs avec paramètres URL et formulaires falsifiés.
