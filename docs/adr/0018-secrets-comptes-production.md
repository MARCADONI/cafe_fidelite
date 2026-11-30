# ADR-0018 — Gestion des secrets et comptes de correction

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

Les identifiants de démonstration de la V3 sont connus et documentés dans le dépôt GitHub.

Le passage à un environnement accessible sur Internet nécessite une configuration distincte.

## Options envisagées

- Réutiliser les secrets de développement.
- Utiliser un gestionnaire de secrets AWS.
- Générer des secrets propres au serveur et les conserver dans un fichier .env privé.

## Décision

Générer une nouvelle clé secrète Django et un nouveau mot de passe PostgreSQL directement sur EC2.

Conserver les secrets dans un fichier .env exclu du dépôt Git et protégé par des permissions restrictives.

Remplacer les mots de passe publics des comptes de démonstration par des mots de passe uniques réservés à la correction.

## Justification

Cette solution respecte le périmètre du devoir sans introduire de service AWS supplémentaire.

## Conséquences positives

- Séparation des configurations locale et distante.
- Absence de secrets de production dans Git.
- Invalidation des anciens mots de passe publics.
- Conservation des rôles métier existants.

## Conséquences négatives

- Gestion manuelle des secrets.
- Nécessité de protéger les sauvegardes.
- Risque de réinitialisation des comptes si seed_demo_v3 est relancé.
- Absence de protection du transport des identifiants avec HTTP.

## Validation

Vérifier DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, l'exclusion du fichier .env et l'invalidation des anciens mots de passe.

Les nouveaux mots de passe sont transmis uniquement par courriel au professeur.