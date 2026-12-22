# ADR-0030 — Architecture ALB, deux EC2 et RDS

## Statut

Proposé

## Décision

La V5 utilise deux instances EC2 applicatives identiques derrière un Application Load Balancer.

PostgreSQL est hébergé dans RDS PostgreSQL privé. Aucun conteneur PostgreSQL n'est exécuté sur les instances EC2 V5.

## Portée

- ALB sur le port 80;
- deux instances EC2 dans un seul groupe de sécurité applicatif;
- RDS privé inaccessible depuis Internet;
- aucune mise à l'échelle automatique, région multiple ou RDS Multi-AZ.
