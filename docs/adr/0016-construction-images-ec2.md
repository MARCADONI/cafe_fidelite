# ADR-0016 — Construction des images sur EC2

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

Le déploiement nécessite de construire l'image Docker de l'application Django.

## Options envisagées

- Construire les images localement puis les transférer.
- Utiliser un registre d'images Docker.
- Construire directement sur EC2.

## Décision

Construire l'image applicative directement sur le serveur EC2 à partir du code source récupéré depuis GitHub.

Le dépôt est accessible au serveur par une Deploy Key SSH en lecture seule.

## Justification

Cette solution évite la configuration d'un registre supplémentaire et facilite la reproduction du déploiement à partir d'un tag Git.

## Conséquences positives

- Procédure simple.
- Absence de registre privé supplémentaire.
- Construction adaptée à l'architecture du serveur.
- Traçabilité de la version source.

## Conséquences négatives

- Consommation temporaire de mémoire et de CPU.
- Temps de déploiement plus long.
- Dépendance à GitHub et aux dépôts de dépendances.

Un espace swap de 2 Gio est prévu pour limiter les risques de manque de mémoire.

## Validation

Exécuter le script infra/deploy.sh et vérifier l'état des conteneurs ainsi que l'endpoint /health/.