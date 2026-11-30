# ADR-0015 — Infrastructure AWS EC2

**Statut :** Accepté  
**Date :** 30 novembre 2026

## Contexte

La version 3 fonctionne avec Docker Compose sur une machine locale. Le devoir 4 exige son déploiement sur Internet, sans dépense réelle et sur une seule instance EC2.

## Options envisagées

- Une instance EC2 avec tous les services conteneurisés.
- Plusieurs instances spécialisées.
- Des services AWS gérés, notamment RDS.

## Décision

Utiliser une seule instance EC2 sous Ubuntu, hébergeant Django, Gunicorn, Nginx et PostgreSQL avec Docker Compose.

L'instance existante se trouve dans la région us-east-2. Elle est conservée afin d'éviter de recréer inutilement une infrastructure déjà fonctionnelle.

## Justification

Cette approche respecte la contrainte d'une seule instance, limite la consommation des crédits et réutilise l'architecture du devoir 3.

Les architectures distribuées et les services gérés sont écartés conformément aux contraintes du devoir.

## Conséquences positives

- Infrastructure simple.
- Réutilisation de Docker Compose.
- Administration centralisée.
- Consommation de ressources limitée.

## Conséquences négatives

- Point unique de défaillance.
- Ressources partagées entre les services.
- Hébergement aux États-Unis plutôt qu'au Canada.

## Validation

Vérifier le type d'instance, son admissibilité au plan gratuit, sa région et la présence d'une seule instance active.