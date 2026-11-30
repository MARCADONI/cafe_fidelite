# ADR-0021 — Adresse IP publique et report du HTTPS

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

L'application doit être accessible depuis Internet. Le nom de domaine et le HTTPS constituent un bonus facultatif du devoir.

## Options envisagées

- Adresse IPv4 publique attribuée automatiquement.
- Adresse Elastic IP.
- Nom de domaine associé à une adresse stable et certificat TLS.

## Décision

Conserver l'adresse IPv4 publique de l'instance existante pour la remise obligatoire.

Ne pas ajouter de nom de domaine ni de configuration HTTPS dans l'immédiat.

Prioriser la validation des exigences A1 à A9.

## Justification

Cette décision limite les modifications d'infrastructure et permet de consacrer le temps disponible aux exigences obligatoires.

## Conséquences positives

- Configuration simple.
- Absence de gestion DNS.
- Absence de configuration supplémentaire de certificats.
- Déploiement rapide.

## Conséquences négatives

- L'adresse publique peut changer après un arrêt suivi d'un démarrage.
- Les communications HTTP ne sont pas chiffrées.
- Les identifiants et cookies de session sont exposés aux risques d'interception réseau.
- Le bonus HTTPS n'est pas obtenu.

## Mesures de limitation

Utiliser exclusivement des données fictives et des comptes dédiés à la correction.

Ne pas réutiliser de mots de passe personnels.

Maintenir l'instance en fonctionnement jusqu'à la confirmation de la fin de la correction.

## Évolution future

Une mise à jour pourra introduire une adresse stable, un nom de domaine, un certificat TLS valide et une redirection HTTP vers HTTPS.

## Validation

Vérifier l'accès à l'adresse publique depuis un navigateur externe et documenter l'URL de correction.