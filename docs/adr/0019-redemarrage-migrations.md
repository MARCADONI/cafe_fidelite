# ADR-0019 — Redémarrage automatique et migrations

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

L'application doit redevenir disponible automatiquement après un redémarrage de l'instance EC2.

L'ADR-0013 de la V3 prévoit déjà l'application des migrations Django au démarrage du conteneur.

## Options envisagées

- Redémarrage manuel des services.
- Gestion des services par un mécanisme systemd supplémentaire.
- Démarrage automatique de Docker et politiques de redémarrage des conteneurs.

## Décision

Activer Docker au démarrage du système et appliquer la politique unless-stopped aux trois services.

Conserver l'application automatique des migrations Django au démarrage du conteneur applicatif.

Effectuer une sauvegarde PostgreSQL avant chaque mise à jour.

## Justification

Cette solution prolonge les mécanismes existants de la V3 et évite l'introduction d'un orchestrateur supplémentaire.

## Conséquences positives

- Reprise automatique après redémarrage.
- Conservation de la procédure de migration existante.
- Réduction des interventions manuelles.
- Persistance des données grâce au volume PostgreSQL.

## Conséquences négatives

- Une migration défaillante peut empêcher le démarrage.
- Certaines migrations peuvent être incompatibles avec un retour arrière.
- Un conteneur arrêté volontairement ne redémarre pas nécessairement automatiquement.

## Relation avec les ADR précédents

Cet ADR complète l'ADR-0013 sans remplacer sa décision concernant les migrations.

## Validation

Redémarrer l'instance EC2, vérifier les conteneurs sans exécuter docker compose up et comparer les données avant et après le redémarrage.