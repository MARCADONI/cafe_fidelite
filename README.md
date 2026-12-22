# Café Fidélité — Version 5

## État actuel

La V5 ajoute les promotions, leur gestion par rôle et succursale, les rapports promotionnels basés sur les effets historiques des achats, ainsi qu'une configuration PostgreSQL/Docker préparée pour deux instances applicatives.

La préparation technique est présente dans le dépôt, mais aucun déploiement AWS V5 ni aucune ressource AWS n'ont été créés dans cette intervention. Les sections V3 et V4 plus bas décrivent l'historique et ne constituent pas les procédures de déploiement V5.

## Développement et validation

```bash
uv sync --locked
uv run python manage.py migrate --settings=config.settings.local
uv run python manage.py runserver --settings=config.settings.local
```

La configuration locale utilise SQLite. Pour les contrôles :

```bash
uv run pytest
uv run python manage.py check --settings=config.settings.test
uv run python manage.py makemigrations --check --dry-run --settings=config.settings.test
uv run ruff check .
uv run pre-commit run --all-files
```

Les tests PostgreSQL doivent utiliser une base dédiée non-production :

```bash
TEST_DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/TEST_DATABASE \
  uv run pytest --ds=config.settings.postgres_test
```

La configuration V5 est distincte de la composition locale et de la composition V4. Elle attend une `DATABASE_URL` PostgreSQL externe, ne lance pas PostgreSQL sur l'instance applicative et ne migre pas automatiquement au démarrage. Après une sauvegarde et avec une configuration d'environnement validée, `bash infra/migrate-v5.sh` exécute les migrations une seule fois.

Consulter [la conception](docs/conception.md), [le guide de déploiement](docs/deploiement.md) et les [ADR](docs/adr/) pour les détails V5. Ne pas utiliser les instructions Docker historiques V3/V4 pour un déploiement V5.

---

## Historique — Version 3
Présentation
Café Fidélité est une application web de gestion des programmes de fidélité destinée à un réseau de cafés.

Ce projet est réalisé dans le cadre du cours 8INF228 — Adaptation et qualité des applications, à l'Université du Québec à Chicoutimi (UQAC).

La version 3 introduit la gestion multisite, le partage des soldes entre succursales et une architecture conteneurisée utilisant PostgreSQL.
Fonctionnalités
Gestion des clients
- Création et recherche des clients.
- Consultation des soldes de fidélité.
- Consultation des cartes prépayées.
- Fusion des fiches clients.
- Anonymisation des renseignements personnels.
Programme de fidélité
- Accumulation des étampes lors des achats payants.
- Attribution de récompenses selon une règle configurable.
- Utilisation des récompenses dans toutes les succursales.
- Conservation de l'historique des mouvements.
- Gestion des annulations.
Cartes prépayées
- Émission de cartes de 11 cafés.
- Utilisation des cartes dans toutes les succursales.
- Consultation du nombre de cafés restants.
- Annulation des ventes et des consommations.
Gestion multisite
- Création de nouvelles succursales sans modification du code.
- Affectation des employés aux succursales.
- Sélection de la succursale active.
- Partage des clients, des récompenses et des cartes prépayées.
- Identification de la succursale de chaque transaction.
Rapports et administration
- Rapports statistiques par période.
- Rapports par succursale.
- Rapports globaux du réseau.
- Journal d'audit.
- Configuration des règles de fidélité.
- Gestion des permissions.
Technologies utilisées
Technologie	Utilisation
Python 3.13	Langage de programmation
Django	Framework web
PostgreSQL 17	Base de données de production
SQLite	Base de données de développement
Bootstrap 5	Interface utilisateur
Django Crispy Forms	Gestion des formulaires
Docker Compose	Orchestration des conteneurs
Gunicorn	Serveur applicatif
Nginx	Proxy inverse
WhiteNoise	Gestion des fichiers statiques
Git et GitHub	Gestion des versions


Architecture
L'application sépare les responsabilités entre les modèles, les services métier, les vues et les interfaces utilisateurs.
```mermaid
flowchart LR
    U[Navigateur] --> N[Nginx]
    N --> A[Django / Gunicorn]
    A --> P[(PostgreSQL)]
    P --> V[(Volume persistant)]
```
Seul Nginx est accessible depuis l'ordinateur hôte, sur le port 8000.

Les conteneurs Django et PostgreSQL communiquent par les réseaux Docker.
Installation en production locale
Prérequis
- Git.
- Docker.
- Docker Compose (commande docker compose).
- Python 3 pour la génération des secrets.
Les commandes doivent être exécutées dans le répertoire contenant manage.py et docker-compose.yml.
1. Configuration
Sous Linux ou macOS :
cp .env.example .env
Sous Windows PowerShell :
Copy-Item .env.example .env
Cette opération doit uniquement être effectuée lors d'une nouvelle installation.

Générer les secrets de l'application :
python -c "import secrets; from pathlib import Path; p=Path('.env'); s=p.read_text(); s=s.replace('DJANGO_SECRET_KEY=CHANGE_ME', 'DJANGO_SECRET_KEY='+secrets.token_urlsafe(64)); s=s.replace('CHANGE_ME', secrets.token_hex(24)); p.write_text(s, encoding='utf-8')"
Ne pas régénérer ces secrets après l'initialisation de PostgreSQL sans mettre à jour les identifiants de la base existante.

Le fichier .env contient des informations sensibles et ne doit jamais être ajouté au dépôt Git.
2. Démarrage
docker compose up --build -d
Les migrations Django sont appliquées automatiquement au démarrage du conteneur applicatif.
3. Vérification
docker compose ps
Les trois services doivent être opérationnels :
- db
- app
- nginx
Application :

http://localhost:8000

Administration :

http://localhost:8000/admin/

Vérification de santé :

http://localhost:8000/health/
4. Données de démonstration
Pour une installation neuve destinée à la démonstration :
docker compose exec app python manage.py seed_demo_v3
Cette commande est destinée aux environnements de démonstration et ne doit pas être exécutée sur une base de production réelle.

Les données de démonstration comprennent deux succursales :
Code	Établissement
CAFE01	Café principal
CAFE02	Café secondaire


Comptes de démonstration
Rôle	Identifiant	Mot de passe	Succursale
Barista	barista_demo	Compte local uniquement	CAFE01 et CAFE02
Gérant 1	gerant_demo	Compte local uniquement	CAFE01
Gérant 2	gerant2_demo	Compte local uniquement	CAFE02
Propriétaire	proprietaire_demo	Compte local uniquement	Ensemble du réseau


Ces comptes sont exclusivement destinés à la démonstration de l'application.

Les comptes sont destinés uniquement aux environnements de démonstration locaux. Ne pas utiliser les valeurs de démonstration comme secrets de production; changer les mots de passe avant toute exposition réseau.
Clients de démonstration
Client	Téléphone	Scénario
Alice Demo V3	4185550101	Accumulation d'étampes dans les deux cafés et utilisation d'une récompense au café secondaire
Jean Demo V3	4185550102	Achat d'une carte prépayée au café principal et consommation de trois cafés au café secondaire
Sophie Demo V3	4185550103	Trois achats payants répartis entre les deux succursales


Les transactions sont réparties sur plusieurs jours afin de permettre la démonstration des rapports statistiques par période et par succursale.
5. Administration technique
Pour créer un superutilisateur Django :
docker compose exec app python manage.py createsuperuser
Le superutilisateur est un compte d'administration technique distinct du rôle métier Propriétaire.
Rôles et permissions
Fonctionnalité	Barista	Gérant	Propriétaire
Enregistrer un achat	Oui	Oui	Oui
Utiliser une récompense	Oui	Oui	Oui
Émettre une carte	Oui	Oui	Oui
Annuler une transaction	Non	Sa succursale	Toutes
Consulter les rapports	Non	Sa succursale	Toutes
Fusionner les clients	Non	Non	Oui
Anonymiser les clients	Non	Non	Oui
Configurer la fidélité	Non	Non	Oui
Gérer les succursales	Non	Non	Oui


Les permissions sont vérifiées côté serveur.

Les restrictions ne reposent pas uniquement sur les éléments visibles dans l'interface.
Scénario de démonstration multisite
1. Se connecter avec le compte barista.
2. Sélectionner CAFE01.
3. Rechercher ou créer un client.
4. Enregistrer des achats payants.
5. Sélectionner CAFE02.
6. Retrouver le même client.
7. Utiliser une récompense disponible.
8. Émettre une carte prépayée dans une succursale.
9. Consommer un café prépayé dans l'autre succursale.
10. Vérifier les soldes globaux du client.
11. Se connecter avec le compte gérant et consulter les rapports locaux.
12. Se connecter avec le compte propriétaire et consulter les rapports du réseau.
Tests automatisés
Les tests de l'application peuvent être exécutés contre PostgreSQL avec la commande :
docker compose exec app python manage.py test cafe_fidelite.loyalty.tests --verbosity=2
Les tests couvrent notamment :
- Les règles de fidélité.
- Les cartes prépayées.
- Les annulations.
- Les rapports statistiques.
- La fusion des clients.
- L'anonymisation.
- Les permissions.
- Les transactions multisites.
- Les restrictions d'accès entre succursales.
Les résultats historiques V3 ci-dessous ne décrivent pas la suite actuelle. Les résultats V5 réellement vérifiés sont consignés dans `AI-USAGE.md`.
Consultation des soldes
Pour consulter les soldes des clients :
docker compose exec app python manage.py balances
Cette commande permet de vérifier les étampes, les récompenses disponibles et les cafés restants sur les cartes prépayées.

Les soldes sont globaux à l'échelle du réseau.

Pour consulter les options disponibles :
docker compose exec app python manage.py balances --help
# Ensemble du reseau
docker compose exec app python manage.py balances

# Premier cafe
docker compose exec app python manage.py balances --succursale CAFE01

# Deuxieme cafe
docker compose exec app python manage.py balances --succursale CAFE02
Migration depuis la version 2
La version 3 conserve les migrations des versions précédentes.

Les données historiques sont associées à la première succursale, CAFE01.

La procédure de migration comprend :
1. La sauvegarde de la base SQLite V2.
2. La consultation des soldes avant migration.
3. L'application des migrations Django V3 sur une copie.
4. L'exportation des données.
5. L'importation dans PostgreSQL.
6. La comparaison des soldes avant et après migration.
7. La vérification des transactions historiques.
Consulter le document [Migration des données](docs/migration.md).

Ne pas charger les données de démonstration V3 avant d'avoir terminé la vérification des données historiques.
Mode développement
Le mode développement utilise SQLite et une configuration distincte de la production.
Installation des dépendances
Installer uv au préalable.
uv sync
Application des migrations
uv run python manage.py migrate --settings=config.settings.local
Démarrage du serveur
uv run python manage.py runserver --settings=config.settings.local
L'application est accessible à l'adresse :

http://127.0.0.1:8000
Tests en développement
uv run python manage.py test cafe_fidelite.loyalty.tests --settings=config.settings.local
Le serveur de développement ne doit pas être utilisé en production.
Commandes Docker utiles
Commande	Description
docker compose up --build -d	Construire et démarrer
docker compose ps	Vérifier les conteneurs
docker compose logs -f app	Consulter les journaux Django
docker compose logs -f db	Consulter les journaux PostgreSQL
docker compose stop	Arrêter les services
docker compose down	Supprimer les conteneurs et réseaux
docker compose up -d	Redémarrer les services


Les données PostgreSQL sont conservées dans le volume nommé postgres_data.

Ne jamais utiliser docker compose down -v lorsqu'il faut conserver les données.
Documentation
- [Document de conception](docs/conception.md)
- [Rétrospective de la V2](docs/retrospective-v2.md)
- [Procédure de migration](docs/migration.md)
- [Décisions architecturales — ADR](docs/adr/)
- [Déclaration d'utilisation de l'IA](AI-USAGE.md)
Limites
L'application ne traite aucun paiement et ne fournit pas d'espace client.

Le déploiement est local et repose sur une seule instance applicative.

Le déploiement cloud, la réplication, l'équilibrage de charge et la configuration HTTPS publique ne font pas partie de cette version.
État de validation
Vérification	Résultat observé
Tests SQLite	94/94 réussis (7,968 s)
Construction Docker	Réussie
Connexion Django à PostgreSQL	Validée
Trois conteneurs et endpoint /health/	Healthy
Compteurs historiques SQLite/PostgreSQL	Identiques pour les six modèles vérifiés
Soldes PostgreSQL et comparaison intégrale	À confirmer
Attribution des transactions à CAFE01	À confirmer sous PostgreSQL
Tests PostgreSQL	À confirmer
Persistance après redémarrage	À confirmer
Installation neuve et tests manuels	À confirmer


Voir [les résultats de migration](docs/migration.md#12-résultats-de-notre-vérification).
Auteurs
Projet réalisé dans le cadre du cours 8INF228 — Adaptation et qualité des applications.

Université du Québec à Chicoutimi.
Version
Café Fidélité — V3.


## Version 4 — Déploiement sur AWS

### Présentation

Café Fidélité V4 représente le déploiement sur Internet du système de fidélité développé lors des trois premiers devoirs du cours 8INF228 — Adaptation et qualité des applications.

Cette version conserve les fonctionnalités métier de la V3 et introduit un environnement de production hébergé sur Amazon Web Services.

### Application en ligne

**URL de production :** http://3.145.128.50/

**Endpoint de santé :** http://3.145.128.50/health/

**Version cible :** v4.0.0

### Infrastructure de production

| Composant | Technologie |
|---|---|
| Hébergement | Amazon EC2 |
| Région AWS | us-east-2 — Ohio |
| Système d'exploitation | Ubuntu Server |
| Conteneurisation | Docker |
| Orchestration | Docker Compose |
| Application | Python / Django |
| Serveur WSGI | Gunicorn |
| Proxy inverse | Nginx |
| Base de données | PostgreSQL 17.6 |
| Persistance | Volume Docker postgres_data |
| Configuration | Variables d'environnement |

### Évolutions de la version 4

- Déploiement de l'application sur une instance Amazon EC2.
- Configuration spécifique à l'environnement de production.
- Isolation réseau des services internes.
- Gestion des secrets de production.
- Sécurisation des comptes de correction.
- Configuration du redémarrage automatique.
- Procédures de sauvegarde et de restauration PostgreSQL.
- Scripts d'automatisation.
- Documentation du déploiement et de l'exploitation.
- Suivi des coûts et des crédits AWS.

### Démarrage en production

Le fichier Docker Compose de la V3 est conservé. Un fichier supplémentaire permet d'adapter la configuration à AWS.

```bash
docker compose -f docker-compose.yml \
  -f compose.prod.yaml up -d --build
```

Vérification des services :

```bash
docker compose -f docker-compose.yml \
  -f compose.prod.yaml ps
```

Vérification de la disponibilité :

```bash
curl http://localhost/health/
```

Résultat attendu :

```json
{"status": "healthy"}
```

### Automatisation

Les scripts du dossier infra permettent de simplifier les opérations de déploiement et de maintenance.

| Script | Description |
|---|---|
| infra/bootstrap.sh | Installation des dépendances et de Docker |
| infra/deploy.sh | Construction et démarrage de l'application |
| infra/backup.sh | Sauvegarde PostgreSQL |
| infra/restore.sh | Restauration dans une base distincte |

### Comptes de correction

Les comptes suivants sont réservés à la démonstration et à la correction.

| Identifiant | Rôle | Périmètre |
|---|---|---|
| proprietaire_demo | Propriétaire | Toutes les succursales |
| gerant_demo | Gérant | CAFE01 |
| gerant2_demo | Gérant | CAFE02 |
| barista_demo | Barista | CAFE01 et CAFE02 |

Les mots de passe de production ne sont pas publiés dans le dépôt GitHub.

Ils sont transmis exclusivement par courriel au professeur.

Les anciens mots de passe de démonstration de la V3 ne doivent plus permettre de se connecter à l'environnement AWS.

### Sécurité

La configuration de production prévoit :

- DEBUG désactivé.
- Hôtes autorisés explicitement configurés.
- Origines CSRF configurées.
- Secrets distincts de ceux du développement.
- Fichier .env exclu du dépôt Git.
- Exposition publique du proxy Nginx uniquement.
- Accès SSH restreint.
- Base de données inaccessible directement depuis Internet.

L'environnement pédagogique utilise des données fictives. Le HTTPS n'est pas activé dans cette version.

### Documentation V4

- [Guide de déploiement AWS](docs/deploiement.md)
- [Document de conception](docs/conception.md)
- [Décisions architecturales](docs/adr/)
- [Preuves de déploiement](docs/preuves/)
- [Scripts d'automatisation](infra/)
- [Déclaration d'utilisation de l'intelligence artificielle](AI-USAGE.md)

### Limites

Le déploiement repose sur une seule instance EC2, sans réplication ni équilibrage de charge.

L'adresse IPv4 publique peut changer après un arrêt suivi d'un démarrage de l'instance.

Le nom de domaine et le HTTPS sont reportés.

### État de validation

Les résultats des vérifications A1 à A9 sont présentés dans le guide de déploiement.
