Conception — Évolution vers la version 3
1. Objectif
La version 3 de Café Fidélité étend la version 2 afin de permettre la gestion de plusieurs succursales d'un même réseau de cafés.

Les fonctionnalités existantes sont conservées. Les principales évolutions sont :
- La gestion de plusieurs succursales.
- Le partage des clients et des programmes de fidélité.
- La gestion des permissions par succursale.
- L'introduction du rôle de propriétaire.
- La production de rapports locaux et globaux.
- Le remplacement de SQLite par PostgreSQL en production.
- La conteneurisation de l'application.
2. Architecture applicative
L'application conserve une architecture organisée autour de plusieurs responsabilités :
Composant	Responsabilité
models.py	Modèle de domaine et contraintes d'intégrité
services.py	Règles métier et transactions
services_succursales.py	Gestion des accès aux succursales
views.py	Traitement des requêtes et contrôle d'accès
forms.py	Validation des formulaires
templates/	Interfaces utilisateurs
admin.py	Administration du système
tests.py	Validation automatisée des fonctionnalités


La logique métier reste séparée des interfaces afin de faciliter les évolutions futures.
3. Modèle de domaine V3
3.1 Nouveaux modèles
Succursale

Représente un café appartenant au réseau.

Attributs principaux :
- id
- nom
- code
- adresse
- active
- date_creation
Le code identifie chaque succursale de manière unique.

AffectationSuccursale

Représente l'affectation d'un employé à une succursale.

Attributs principaux :
- id
- employe
- succursale
- active
- date_affectation
Ce modèle permet de gérer les accès sans modifier directement la structure du compte utilisateur.
3.2 Diagramme du modèle de domaine
```mermaid
erDiagram
    CLIENT ||--o| FIDELITE : possede
    CLIENT ||--o{ CARTE_PREPAYEE : possede
    CLIENT ||--o{ ACHAT : effectue
    CLIENT ||--o{ MOUVEMENT_FIDELITE : concerne

    SUCCURSALE ||--o{ ACHAT : enregistre
    SUCCURSALE ||--o{ EMISSION_CARTE : enregistre
    SUCCURSALE ||--o{ ANNULATION : concerne
    SUCCURSALE o|--o{ JOURNAL_AUDIT : concerne

    USER ||--o{ AFFECTATION_SUCCURSALE : recoit
    SUCCURSALE ||--o{ AFFECTATION_SUCCURSALE : contient

    CARTE_PREPAYEE o|--o{ ACHAT : utilisee
    CARTE_PREPAYEE ||--o| EMISSION_CARTE : origine

    ACHAT o|--o| ANNULATION : annule
    EMISSION_CARTE o|--o| ANNULATION : annule

    ACHAT o|--o{ MOUVEMENT_FIDELITE : genere
    ANNULATION o|--o{ MOUVEMENT_FIDELITE : genere

    USER o|--o{ ACHAT : enregistre
    USER o|--o{ ANNULATION : autorise
    USER o|--o{ REGLE_FIDELITE : configure
    USER o|--o{ JOURNAL_AUDIT : effectue
```
Une annulation concerne soit un achat, soit une émission de carte, mais jamais les deux simultanément.

Le diagramme présente les principales relations du domaine et ne représente pas toutes les relations secondaires héritées de la V2.
3.3 Données globales et locales
Données globales	Données associées à une succursale
Clients	Achats payants
Soldes de fidélité	Utilisations des récompenses
Cartes prépayées	Consommations prépayées
Règles de fidélité	Émissions de cartes
Comptes utilisateurs	Annulations


Les soldes de fidélité et les cartes prépayées appartiennent au client, indépendamment de la succursale.

Ainsi, un client peut accumuler des étampes dans un café et utiliser sa récompense dans un autre.
4. Gestion des permissions
Trois rôles métier sont définis.
Fonctionnalité	Barista	Gérant	Propriétaire
Rechercher un client	Oui	Oui	Oui
Enregistrer un achat	Oui	Oui	Oui
Utiliser une récompense	Oui	Oui	Oui
Émettre une carte prépayée	Oui	Oui	Oui
Annuler une transaction	Non	Sa succursale	Toutes
Consulter les rapports	Non	Sa succursale	Toutes
Consulter le journal d'audit	Non	Sa succursale	Global
Fusionner des clients	Non	Non	Oui
Anonymiser un client	Non	Non	Oui
Modifier les règles de fidélité	Non	Non	Oui
Administrer les succursales	Non	Non	Oui


Un barista peut être affecté à plusieurs succursales. Un gérant est affecté à une seule succursale active. Le propriétaire dispose d'un accès global.
4.1 Vérifications côté serveur
Les permissions sont vérifiées à plusieurs niveaux :
1. Authentification de l'utilisateur.
2. Vérification de son rôle.
3. Détermination des succursales autorisées.
4. Validation de la succursale active.
5. Vérification de l'appartenance de la transaction à la succursale autorisée.
6. Exécution de l'opération métier.
Les services métier effectuent également des vérifications afin de ne pas dépendre uniquement des contrôles effectués dans les interfaces.

Une modification manuelle d'un identifiant dans une URL ou un formulaire ne doit pas permettre de contourner les restrictions.
5. Gestion des transactions
Chaque transaction est associée à la succursale dans laquelle elle a été réalisée.

Les opérations qui modifient les soldes utilisent des transactions atomiques afin de préserver la cohérence des données.

Les annulations sont associées à la succursale de la transaction originale.

Les mouvements de fidélité et les journaux d'audit permettent de conserver la traçabilité des opérations.
6. Rapports statistiques
Deux niveaux de rapports sont disponibles :
- Rapport local : transactions d'une succursale.
- Rapport global : transactions de l'ensemble du réseau.
Les rapports utilisent la succursale associée aux transactions et excluent les opérations annulées.

Les soldes de fidélité restent globaux et ne doivent pas être additionnés plusieurs fois lorsque plusieurs succursales sont sélectionnées.
7. Architecture de déploiement
L'architecture de production locale repose sur Docker Compose et trois conteneurs :
- Nginx : proxy inverse.
- Django avec Gunicorn : serveur applicatif.
- PostgreSQL : serveur de base de données.
```mermaid
flowchart TD
    U["Navigateur — cafés A et B"]
    subgraph HOST["Machine hôte — Docker Compose"]
        N["nginx — Nginx 1.28<br/>HTTP :80"]
        F(["Réseau frontend"])
        A["app — Django / Gunicorn<br/>HTTP :8000<br/>Utilisateur non-root"]
        B(["Réseau backend — internal: true"])
        P[("db — PostgreSQL 17.6<br/>TCP :5432")]
        V[("Volume nommé postgres_data<br/>/var/lib/postgresql/data")]
        E[".env — configuration hors Git"]
        C["nginx/default.conf — montage en lecture seule"]
        N <-->|HTTP| F
        F <-->|HTTP| A
        A <-->|SQL / psycopg| B
        B <-->|TCP 5432| P
        P ---|Stockage persistant| V
        E -.->|Variables| A
        E -.->|Variables| P
        C -.-> N
    end
    U <-->|"HTTP 127.0.0.1:8000 → :80"| N
```
Les deux cafés sont représentés comme utilisateurs du même service local ; aucun accès distant n'est publié dans cette version. Les nœuds réseau représentent les connexions Docker, et non des conteneurs supplémentaires. Les flèches bidirectionnelles représentent les requêtes et les réponses ; les liens en pointillés représentent la configuration.

Nginx est connecté uniquement au réseau frontend. Le conteneur Django est connecté aux réseaux frontend et backend. PostgreSQL est uniquement connecté au réseau backend, déclaré interne. Aucun port de Django ou PostgreSQL n’est publié sur l’hôte.
7.1 Ports et réseaux
Service	Port interne	Port publié sur l'hôte
Nginx	80	127.0.0.1:8000
Django / Gunicorn	8000	Aucun
PostgreSQL	5432	Aucun


Seul Nginx est directement accessible depuis l'ordinateur hôte.
7.2 Chemin d'une requête
1. L'utilisateur envoie une requête HTTP à Nginx.
2. Nginx transmet la requête à Gunicorn.
3. Django traite la requête et vérifie les permissions.
4. Django interroge PostgreSQL si nécessaire.
5. PostgreSQL renvoie les résultats à Django, qui construit la réponse HTTP transmise au navigateur par Gunicorn et Nginx.
Les fichiers statiques sont collectés lors de la construction de l’image et servis par WhiteNoise dans le conteneur applicatif. Nginx transmet également ces requêtes à Django/Gunicorn.

Au démarrage, Compose attend que PostgreSQL soit sain avant de démarrer app. Le script docker/entrypoint.sh applique les migrations puis lance Gunicorn. Nginx attend à son tour que app soit sain. Les trois services disposent de contrôles de santé.
7.3 Persistance
Les données PostgreSQL sont stockées dans le volume nommé postgres_data, monté sur /var/lib/postgresql/data.

Ce volume permet de conserver les données lors de l'arrêt ou de la recréation des conteneurs, tant qu'il n'est pas supprimé.
7.4 Configuration et sécurité
La configuration de production repose sur des variables d'environnement.

Les secrets ne sont pas intégrés au dépôt Git ni à l'image Docker.

L'architecture prévoit également :
- DEBUG désactivé.
- Exécution de Django avec un utilisateur non privilégié.
- Vérifications de santé des conteneurs.
- Application des migrations au démarrage.
- Journaux sur la sortie standard.
- Gestion des fichiers statiques avec WhiteNoise.
Le déploiement public avec HTTPS est hors du périmètre de cette version.
8. Migration des données
Les migrations Django de la V3 prolongent celles de la V2.

Les transactions historiques sont associées à la première succursale, identifiée par le code CAFE01.

Le transfert vers PostgreSQL doit préserver les identifiants, les relations et les soldes des clients.

La procédure détaillée et les résultats de validation sont présentés dans le document [migration.md](migration.md).
9. Principes de conception
Responsabilité unique — SRP
Les responsabilités liées aux transactions, aux permissions et à la présentation sont séparées.
Ouvert/Fermé — OCP
L'ajout d'une succursale ne nécessite pas de modification du code métier. Une nouvelle succursale peut être créée à partir des fonctionnalités d'administration.
Encapsulation
Les règles de fidélité et les opérations sensibles sont centralisées dans les services métier.
Composition
Les affectations permettent d'associer les employés aux succursales sans créer une hiérarchie de classes utilisateurs pour chaque rôle.
10. Décisions architecturales
Les décisions de la V3 sont documentées dans les ADR suivants :
ADR	Sujet
0008	Gestion des succursales et des affectations
0009	Partage des soldes et des cartes prépayées
0010	Rôles et permissions multisites
0011	Gestion globale des clients
0012	Rapports locaux et globaux
0013	Démarrage et migrations des conteneurs
0014	Gestion des fichiers statiques


Consulter le [répertoire des ADR](adr/) pour les justifications détaillées.
11. Limites et état de validation
La version 3 ne traite aucun paiement et ne fournit pas d'interface destinée aux clients.

L'architecture est conçue pour une instance applicative locale, sans réplication ni équilibrage de charge.

La construction Docker, la connexion PostgreSQL et les contrôles de santé des trois conteneurs ont été vérifiés. Les 94 tests SQLite ont réussi. Les principaux compteurs des données historiques concordent entre SQLite et PostgreSQL. La comparaison complète des données et des soldes PostgreSQL, les tests PostgreSQL, la persistance après redémarrage et les vérifications manuelles restent à confirmer.



# Conception — Évolution vers la version 4

## 1. Objectif

La version 4 de Café Fidélité consiste à déployer sur Internet le système développé lors du devoir 3.

Les fonctionnalités métier, les modèles de données, les services et les permissions multisites sont conservés.

Cette version introduit principalement une évolution de l'infrastructure, de la configuration de production et des procédures d'exploitation.

## 2. Architecture de déploiement

Le système repose sur une instance Amazon EC2 hébergeant trois services orchestrés par Docker Compose.

```mermaid
flowchart TD
    C1["Navigateur - Café Chicoutimi"]
    C2["Navigateur - Café Jonquière"]
    ADM["Administrateur"]

    C1 --> INTERNET["Internet"]
    C2 --> INTERNET

    subgraph AWS["AWS - us-east-2"]
        SG["Security Group<br/>HTTP 80 public<br/>SSH 22 restreint"]

        subgraph EC2["Instance EC2 - Ubuntu"]
            subgraph DOCKER["Docker Compose"]
                NGINX["Nginx :80"]
                APP["Django / Gunicorn :8000"]
                DB["PostgreSQL :5432"]
                VOL[("Volume postgres_data")]

                NGINX -->|Réseau frontend| APP
                APP -->|Réseau backend interne| DB
                DB --- VOL
            end
            ENV["Fichier .env privé"]
            ENV -.-> APP
            ENV -.-> DB
        end

        SG --> NGINX
    end

    INTERNET -->|HTTP 80| SG
    ADM -->|SSH 22| SG
```

Ce diagramme remplace le diagramme de déploiement local de la version 3 pour représenter l'environnement AWS.

## 3. Responsabilités des composants

| Composant | Responsabilité |
|---|---|
| Amazon EC2 | Hébergement de l'application |
| Security Group | Filtrage des connexions entrantes |
| Docker Compose | Orchestration des services |
| Nginx | Réception et transmission des requêtes HTTP |
| Gunicorn | Exécution de l'application Django |
| Django | Logique métier, authentification et permissions |
| PostgreSQL | Stockage relationnel des données |
| Volume Docker | Persistance des données PostgreSQL |
| Fichier .env | Configuration et secrets de production |
| Scripts Bash | Installation, déploiement et exploitation |

## 4. Cheminement d'une requête

Lorsqu'un employé utilise l'application depuis une succursale :

1. Le navigateur envoie une requête HTTP à l'adresse publique de l'instance EC2.
2. Le groupe de sécurité AWS autorise la connexion sur le port 80.
3. Nginx reçoit la requête.
4. Nginx transmet la requête à Gunicorn sur le réseau Docker frontend.
5. Django vérifie l'authentification et les permissions de l'utilisateur.
6. Les services métier exécutent les opérations nécessaires.
7. Django communique avec PostgreSQL sur le réseau backend.
8. PostgreSQL lit ou enregistre les données.
9. Django produit une réponse.
10. Nginx transmet la réponse au navigateur.

Les utilisateurs des deux succursales accèdent ainsi à une base de données centralisée.

## 5. Sécurité

La configuration de production repose sur les mesures suivantes :

- Désactivation du mode DEBUG.
- Restriction des hôtes autorisés.
- Configuration des origines CSRF.
- Génération de nouveaux secrets.
- Isolation réseau de PostgreSQL et de Gunicorn.
- Restriction de l'accès SSH.
- Conservation du fichier .env hors du dépôt Git.
- Remplacement des mots de passe publics de démonstration.
- Conservation des permissions métier définies dans la V3.

Le déploiement utilise actuellement HTTP. L'absence de chiffrement TLS constitue une limite de sécurité. Seules des données fictives et des identifiants dédiés à la correction doivent être utilisés.

## 6. Disponibilité et persistance

Docker est configuré pour démarrer avec le système d'exploitation.

Les conteneurs utilisent la politique de redémarrage unless-stopped.

Les données PostgreSQL sont conservées dans un volume Docker persistant.

Cette architecture vise à permettre la reprise automatique du service après un redémarrage de l'instance EC2.

Elle ne fournit toutefois pas de haute disponibilité en cas de défaillance complète de l'instance.

## 7. Sauvegarde et restauration

La stratégie repose sur les outils PostgreSQL pg_dump et pg_restore.

Les sauvegardes sont conservées dans un répertoire privé, en dehors du dépôt Git.

La restauration de validation est réalisée dans une base distincte de la base de production.

Une copie externe sécurisée est recommandée afin de se protéger contre la perte complète du serveur.

## 8. Déploiement et évolutivité

La configuration Docker Compose de la V3 est conservée.

Le fichier compose.prod.yaml adapte uniquement l'exposition réseau et les politiques de redémarrage.

Les images sont construites sur le serveur EC2 à partir du code source récupéré depuis GitHub.

Les mises à jour sont réalisées à partir de versions identifiées par des tags Git.

Les migrations Django sont appliquées au démarrage du conteneur applicatif, conformément à la stratégie de la V3.

## 9. Décisions architecturales V4

| ADR | Sujet |
|---|---|
| 0015 | Infrastructure AWS EC2 |
| 0016 | Construction des images sur le serveur |
| 0017 | Exposition réseau et surcharge Docker Compose |
| 0018 | Gestion des secrets et comptes de correction |
| 0019 | Redémarrage automatique et migrations |
| 0020 | Sauvegarde et restauration PostgreSQL |
| 0021 | Adresse IP publique et report du HTTPS |

Les décisions détaillées sont disponibles dans le répertoire [ADR](adr/).

## 10. Limites

- Une seule instance EC2.
- Absence de réplication PostgreSQL.
- Absence d'équilibrage de charge.
- Absence de haute disponibilité.
- Adresse IPv4 susceptible de changer après un arrêt suivi d'un démarrage.
- Communications HTTP non chiffrées.
- Création initiale des ressources AWS manuelle.
- Dépendance aux crédits du plan gratuit AWS.

Ces compromis correspondent au périmètre pédagogique du devoir 4.

## 11. Documentation et validation

La procédure complète d'installation, de configuration, de mise à jour et de maintenance est présentée dans le [guide de déploiement](deploiement.md).

Les résultats des vérifications et les preuves des exigences A1 à A9 sont centralisés dans ce guide.

# Conception — Version 5 : promotions et montée en charge

## 1. Promotion

Une promotion est une règle commerciale qui augmente uniquement le nombre d'étampes attribuées à un achat payant. Elle ne remplace ni le seuil de fidélité ni la gestion des récompenses existantes.

Les promotions appartiennent à une succursale ou à l'ensemble du réseau. Une promotion peut être définie sur une période ou être récurrente pour un jour de la semaine.

## 2. Modèle implémenté

`Promotion` conserve :

- l'identité et la portée de la promotion;
- les dates ou la récurrence;
- le nombre total d'étampes attribuées;
- l'état de terminaison et sa date;
- l'utilisateur créateur.

`Achat` conserve la promotion retenue, le seuil historique, les étampes ajoutées, la dette remboursée, les récompenses générées, le nombre total d'étampes promotionnelles et les bonus effectivement attribués. La modification ou la terminaison d'une promotion ne réécrit pas ces effets historiques.

## 3. Règle de calcul

La sélection et l'application sont dans les services, principalement `obtenir_promotion_applicable` et `enregistrer_achat_payant`.

Lors d'un achat payant :

1. Verrouiller le solde de fidélité et déterminer le seuil historique applicable.
2. Sélectionner une promotion correspondant à la succursale, au jour et à la période.
3. Rembourser la dette d'étampes en priorité avec les étampes de l'achat.
4. Ajouter les étampes restantes au solde et générer les récompenses selon le seuil.
5. Enregistrer l'achat et ses mouvements dans la transaction atomique.

Les promotions ne s'empilent pas. Celle offrant le plus d'étampes est prioritaire; en cas d'égalité, la promotion locale l'emporte, puis l'identifiant assure un ordre déterministe. Les dates sont évaluées en `America/Toronto`; les bornes de période sont inclusives. Une création rétroactive est refusée. Une promotion déjà commencée peut être modifiée pour les achats futurs, mais sa date de début reste inchangée.

## 4. Annulations et dettes

L'annulation d'un achat promotionnel utilise exclusivement les effets enregistrés sur `Achat`, sans recalculer la promotion actuellement définie. Elle retire les étampes ajoutées encore disponibles, recrée une dette pour la portion impossible à retirer, rétablit la dette remboursée par l'achat et traite les récompenses selon leur état.

Une récompense générée encore disponible est reconvertie selon le seuil mémorisé. Une récompense déjà consommée demeure dans l'historique; la dette d'étampes compense les effets qui ne peuvent plus être retirés. Les achats prépayés et les cafés gratuits n'obtiennent pas de bonus promotionnels.

## 5. Rapports

Les rapports comptabilisent les étampes bonus enregistrées pour les achats promotionnels non annulés. Les bonus employés au remboursement d'une dette sont inclus, car le rapport utilise la valeur de `Achat.etampes_bonus` plutôt que les étampes nettes ajoutées à la progression.

L'équivalent en cafés gratuits est une estimation calculée comme la somme, pour chaque achat non annulé, de `etampes_bonus / seuil_fidelite_applique`. Les fractions sont additionnées sans arrondi intermédiaire. Les transactions sans seuil historique ne contribuent pas à l'estimation; aucun seuil actuel n'est substitué. Cette estimation ne permet pas d'affirmer qu'une promotion a financé exactement une récompense consommée.

## 6. Interface et permissions

Les services contrôlent les permissions de création, de modification et de terminaison. Un gérant est limité à ses succursales autorisées et ne peut pas gérer une promotion globale. Le propriétaire peut gérer des promotions locales ou globales. Les baristas peuvent consulter les promotions applicables à leur succursale, sans les modifier ni forcer une promotion lors d'un achat.

Le rapport promotionnel réutilise l'architecture et les filtres des rapports existants. Un propriétaire peut choisir une succursale ou le réseau; un gérant ne peut consulter que sa succursale. Les statistiques restent disponibles pour les promotions terminées et expirées.

## 7. Préparation technique

La configuration `compose.v5.yaml` exécute Django et Nginx sans service PostgreSQL local. Les deux instances prévues utilisent la même image et une `DATABASE_URL` externe vers RDS; les sessions utilisent la base partagée. Les fichiers statiques sont collectés dans l'image.

Les migrations ne sont pas exécutées au démarrage des conteneurs applicatifs V5. `infra/migrate-v5.sh` sert à les exécuter explicitement une seule fois après la sauvegarde et avant la mise à jour des instances. Le healthcheck `/health/` teste réellement la base et ne renvoie pas les détails d'une erreur de connexion.

Cette configuration est préparée et validée localement avec PostgreSQL et Docker; elle n'a pas été déployée sur AWS. Les ADR d'infrastructure 0030 à 0037 restent proposés tant que l'équipe n'a pas confirmé leurs décisions.
