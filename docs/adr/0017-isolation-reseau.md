# ADR-0017 — Isolation réseau et configuration Docker Compose

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

La configuration Docker Compose de la V3 expose Nginx pour une utilisation locale. La V4 nécessite un accès public tout en protégeant les services internes.

## Options envisagées

- Modifier directement le fichier Docker Compose existant.
- Exposer individuellement les services.
- Utiliser un fichier Compose supplémentaire pour la production.

## Décision

Conserver le fichier Docker Compose de la V3 et ajouter compose.prod.yaml.

Seul Nginx publie un port applicatif sur l'hôte, le port 80.

Gunicorn et PostgreSQL restent accessibles uniquement par les réseaux Docker nécessaires à leur fonctionnement.

Le groupe de sécurité AWS doit limiter SSH à l'adresse IP de l'administrateur.

## Justification

La surcharge Compose sépare la configuration locale de la configuration AWS sans modifier le code métier.

L'isolation réseau réduit la surface d'exposition de l'application.

## Conséquences positives

- Conservation de la configuration locale.
- Réduction de la surface d'attaque.
- Déploiement spécifique à AWS.
- Absence d'exposition directe de PostgreSQL.

## Conséquences négatives

- Nécessité de préciser les deux fichiers Compose.
- Dépendance à une version compatible avec la directive !override.
- Nécessité de vérifier également les règles AWS.

## Validation

Vérifier les ports publiés avec Docker Compose et les règles entrantes du groupe de sécurité.