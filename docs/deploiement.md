# Guide de déploiement — V4 historique et préparation V5

**Cours :** 8INF228 — Adaptation et qualité des applications  
**Version cible :** v4.0.0  
**Date :** 30 novembre 2026  
**Dépôt :** https://github.com/MARCADONI/cafe_fidelite

> Les sections 1 à 13 documentent le déploiement historique V4 sur une instance EC2 avec PostgreSQL dans Docker. La préparation V5, qui remplace cette topologie, est décrite à la fin du document. La V5 n'a pas été déployée sur AWS dans cette intervention.

## 1. Introduction

Ce document présente la procédure de déploiement de Café Fidélité sur Amazon Web Services (AWS).

L'objectif du devoir 4 est de rendre accessible sur Internet l'application développée lors du devoir 3, tout en conservant ses fonctionnalités, son architecture conteneurisée et sa base de données PostgreSQL.

Le déploiement repose sur une seule instance Amazon EC2 et utilise Docker Compose pour orchestrer les services Django, Gunicorn, Nginx et PostgreSQL.

Aucune nouvelle fonctionnalité métier n'est prévue dans cette version.

## 2. Infrastructure AWS

### 2.1 Configuration de l'instance

| Paramètre | Configuration |
|---|---|
| Fournisseur cloud | Amazon Web Services |
| Service | Amazon EC2 |
| Région | us-east-2 — Ohio |
| Nombre d'instances prévu | 1 |
| Nom | cafe-fidelite-v4 |
| Type d'instance | t3.small — à confirmer |
| Processeurs | 2 vCPU — à confirmer |
| Mémoire vive observée | 1,9 Gio |
| Système d'exploitation | Ubuntu Server 24.04 LTS — à confirmer |
| Architecture | x86_64 — à confirmer |
| Stockage prévu | 25 Gio gp3 — à confirmer |
| Swap | 2 Gio |
| Accès administratif | SSH |
| Paire de clés | cafe-fidelite-v4-key — à confirmer |
| Adresse publique | http://[IP_PUBLIQUE] |

La région Ohio a été utilisée lors de la création de l'instance. La région Canada Centre était recommandée, mais n'était pas obligatoire.

L'architecture ne nécessite ni base de données RDS ni équilibreur de charge.

### 2.2 Création de l'instance

Depuis la console AWS :

1. Vérifier que le compte utilise le plan gratuit.
2. Sélectionner la région us-east-2.
3. Accéder au service EC2.
4. Lancer une instance Ubuntu Server.
5. Sélectionner un type d'instance admissible au plan gratuit.
6. Créer une paire de clés SSH au format PEM.
7. Activer l'attribution d'une adresse IPv4 publique.
8. Configurer le groupe de sécurité.
9. Configurer le volume EBS.
10. Lancer l'instance.

### 2.3 Groupe de sécurité

Les règles entrantes cibles sont les suivantes :

| Protocole | Port | Source | Justification |
|---|---|---|---|
| TCP / SSH | 22 | Adresse IP de l'administrateur /32 | Administration distante |
| TCP / HTTP | 80 | 0.0.0.0/0 | Accès public à Nginx |

Les ports 8000 et 5432 ne doivent jamais être exposés directement à Internet.

Le port 443 n'est pas nécessaire pour la version HTTP obligatoire du devoir.

Les règles réellement configurées seront vérifiées dans la section Vérification.

### 2.4 Connexion SSH

Depuis PowerShell sous Windows :

```powershell
ssh -i "$HOME\Downloads\cafe-fidelite-v4-key.pem" ubuntu@IP_PUBLIQUE
```

La clé privée doit être conservée dans un emplacement sécurisé, en dehors du dépôt GitHub.

## 3. Préparation du serveur

### 3.1 Mise à jour du système

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y ca-certificates curl git openssl
```

### 3.2 Installation de Docker

Ajouter la clé du dépôt officiel :

```bash
sudo install -m 0755 -d /etc/apt/keyrings

sudo curl -fsSL \
  https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc

sudo chmod a+r /etc/apt/keyrings/docker.asc
```

Configurer le dépôt :

```bash
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

Installer Docker Engine et Docker Compose :

```bash
sudo apt update

sudo apt install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin
```

### 3.3 Démarrage automatique

```bash
sudo systemctl enable --now docker
sudo systemctl enable --now containerd
sudo usermod -aG docker "$USER"
```

Se déconnecter et se reconnecter afin d'appliquer les permissions.

L'appartenance au groupe docker est réservée aux administrateurs du serveur, car elle confère des privilèges élevés.

### 3.4 Vérification des installations

```bash
docker --version
docker compose version
git --version
free -h
```

Versions observées sur le serveur :

| Composant | Version |
|---|---|
| Docker Engine | 29.10.1 |
| Docker Compose | v5.8.1 |
| Git | 2.53.0 |

### 3.5 Configuration du swap

Un espace swap de 2 Gio permet de réduire les risques de manque de mémoire pendant la construction des images.

Vérifier d'abord qu'aucun swap n'existe et que le disque dispose d'un espace suffisant.

```bash
swapon --show
df -h /
```

Si nécessaire :

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

Rendre la configuration persistante :

```bash
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Ne pas ajouter cette ligne une deuxième fois si elle existe déjà.

## 4. Récupération du projet

### 4.1 Authentification GitHub

Une Deploy Key SSH en lecture seule permet au serveur de récupérer le dépôt privé sans utiliser les identifiants personnels d'un membre de l'équipe.

```bash
ssh-keygen -t ed25519 \
  -C "cafe-fidelite-ec2" \
  -f ~/.ssh/github_deploy
```

Ajouter uniquement le contenu de la clé publique `github_deploy.pub` dans les paramètres Deploy keys du dépôt GitHub.

L'option Allow write access doit rester désactivée.

Configurer le fichier `~/.ssh/config` :

```text
Host github.com
    HostName github.com
    User git
    IdentityFile ~/.ssh/github_deploy
    IdentitiesOnly yes
```

```bash
chmod 600 ~/.ssh/config
ssh -T git@github.com
```

Vérifier l'empreinte officielle du serveur GitHub lors de la première connexion.

### 4.2 Clonage du dépôt

Pour reproduire le déploiement après publication du tag final :

```bash
mkdir -p ~/applications
cd ~/applications

git clone git@github.com:MARCADONI/cafe_fidelite.git

cd cafe_fidelite
git checkout v4.0.0
```

Pendant le développement du devoir 4, la branche `devoir4` est utilisée.

## 5. Configuration de production

### 5.1 Fichier d'environnement

Le fichier `.env` contient les paramètres propres au serveur de production.

```bash
umask 077
cp -n .env.example .env
chmod 600 .env
```

Il doit être ignoré par Git.

```bash
git check-ignore -v .env
```

### 5.2 Variables d'environnement

| Variable | Valeur ou configuration de production |
|---|---|
| DJANGO_SETTINGS_MODULE | config.settings.production |
| DJANGO_DEBUG | False |
| DJANGO_SECRET_KEY | Nouvelle clé secrète aléatoire |
| DJANGO_ALLOWED_HOSTS | localhost,127.0.0.1,IP_PUBLIQUE |
| DJANGO_CSRF_TRUSTED_ORIGINS | http://IP_PUBLIQUE |
| DJANGO_ADMIN_URL | admin/ |
| DJANGO_LOG_LEVEL | INFO |
| POSTGRES_DB | cafe_fidelite |
| POSTGRES_USER | cafe_user |
| POSTGRES_PASSWORD | Nouveau mot de passe aléatoire |
| DATABASE_URL | postgresql://cafe_user:MOT_DE_PASSE@db:5432/cafe_fidelite |
| CONN_MAX_AGE | 60 |
| DJANGO_SECURE_SSL_REDIRECT | False |
| DJANGO_SESSION_COOKIE_SECURE | False |
| DJANGO_CSRF_COOKIE_SECURE | False |
| DJANGO_SECURE_HSTS_SECONDS | 0 |
| DJANGO_ACCOUNT_ALLOW_REGISTRATION | False |
| DJANGO_ACCOUNT_EMAIL_VERIFICATION | none |
| GUNICORN_WORKERS | 2 |

Les valeurs secrètes sont générées directement sur le serveur. Elles doivent être différentes des valeurs d'exemple.

La valeur de POSTGRES_PASSWORD doit correspondre au mot de passe utilisé dans DATABASE_URL.

Les paramètres SSL sont désactivés pour le déploiement HTTP. Cette configuration ne chiffre pas les communications entre le navigateur et le serveur. Elle est réservée au contexte pédagogique et aux données fictives.

## 6. Architecture Docker Compose

Le fichier Docker Compose du devoir 3 est conservé.

Un fichier supplémentaire, `compose.prod.yaml`, adapte la configuration à AWS :

```yaml
services:
  nginx:
    ports: !override
      - "80:80"
    restart: unless-stopped

  app:
    restart: unless-stopped

  db:
    restart: unless-stopped
```

Cette configuration permet :

- L'exposition du proxy inverse sur le port 80.
- La conservation des réseaux internes Docker.
- L'isolation de PostgreSQL et de Gunicorn.
- Le redémarrage automatique des conteneurs.
- La conservation de la configuration locale du devoir 3.

## 7. Démarrage de l'application

Vérifier la configuration :

```bash
docker compose -f docker-compose.yml \
  -f compose.prod.yaml config --quiet
```

Construire et démarrer les services :

```bash
docker compose -f docker-compose.yml \
  -f compose.prod.yaml up -d --build
```

Afficher leur état :

```bash
docker compose -f docker-compose.yml \
  -f compose.prod.yaml ps
```

Les trois services doivent être opérationnels :

| Service | Technologie | Port |
|---|---|---|
| app | Django / Gunicorn | 8000 interne |
| db | PostgreSQL 17.6 | 5432 interne |
| nginx | Nginx 1.28.0 | 80 public |

Vérifier la disponibilité :

```bash
curl -i http://localhost/health/
```

Résultat observé lors du premier déploiement :

```text
HTTP/1.1 200 OK
```

```json
{"status": "healthy"}
```

L'application doit également être accessible depuis un navigateur externe à l'adresse publique de l'instance.

## 8. Sécurisation des comptes

Les comptes de démonstration du devoir 3 ne doivent pas conserver leurs anciens mots de passe en production.

Les profils nécessaires à la correction sont :

| Compte | Rôle |
|---|---|
| proprietaire_demo | Propriétaire |
| gerant_demo | Gérant du premier café |
| gerant2_demo | Gérant du deuxième café |
| barista_demo | Barista |

Avant l'initialisation des données, restreindre temporairement l'accès HTTP à l'adresse IP de l'administrateur.

```bash
alias dc='docker compose -f docker-compose.yml -f compose.prod.yaml'

dc exec app python manage.py seed_demo_v3
```

Modifier immédiatement les mots de passe :

```bash
dc exec app python manage.py changepassword proprietaire_demo
dc exec app python manage.py changepassword gerant_demo
dc exec app python manage.py changepassword gerant2_demo
dc exec app python manage.py changepassword barista_demo
```

Vérifier tous les autres comptes existants et désactiver ou sécuriser les comptes non nécessaires.

Les mots de passe de correction sont communiqués uniquement par courriel au professeur.

La commande d'initialisation ne doit pas être relancée après la sécurisation des comptes, car elle peut réinitialiser les mots de passe.

## 9. Mise à jour de l'application

Pour déployer une nouvelle version, par exemple v4.0.1, effectuer d'abord une sauvegarde de la base de données.

```bash
cd ~/applications/cafe_fidelite

bash infra/backup.sh

git fetch origin --tags
git checkout v4.0.1

bash infra/deploy.sh
```

Le tag v4.0.1 doit avoir été publié au préalable.

Les migrations Django sont exécutées par le mécanisme de démarrage de l'application.

Le volume PostgreSQL est conservé pendant la mise à jour.

Ne jamais utiliser `docker compose down -v` pendant une mise à jour, car cette commande supprime les volumes associés au projet.

En cas d'échec, consulter les journaux et vérifier la compatibilité des migrations avant de revenir à une version précédente.

## 10. Exploitation et maintenance

### 10.1 Consultation des journaux

```bash
alias dc='docker compose -f docker-compose.yml -f compose.prod.yaml'

dc logs --tail=100 app
dc logs --tail=100 db
dc logs --tail=100 nginx
```

Suivi en temps réel :

```bash
dc logs -f app
```

### 10.2 Redémarrage des services

```bash
dc restart
```

### 10.3 Redémarrage complet du serveur

```bash
sudo reboot
```

Après reconnexion SSH :

```bash
cd ~/applications/cafe_fidelite

docker compose -f docker-compose.yml \
  -f compose.prod.yaml ps

curl -i http://localhost/health/
```

Les conteneurs doivent revenir automatiquement sans exécuter manuellement la commande `up`.

### 10.4 Persistance des données

Les données PostgreSQL sont stockées dans un volume Docker nommé.

```bash
docker volume ls
```

Ce volume conserve les données lors des redémarrages et des reconstructions des conteneurs.

La conservation des données doit être vérifiée en comparant les enregistrements avant et après le redémarrage.

## 11. Sauvegarde et restauration

### 11.1 Sauvegarde PostgreSQL

```bash
mkdir -p ~/backups
chmod 700 ~/backups
umask 077

BACKUP="$HOME/backups/cafe_fidelite_$(date +%Y%m%d_%H%M%S).dump"

dc exec -T db sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "$BACKUP"
```

Vérifier la réussite de la commande et le contenu du fichier :

```bash
ls -lh "$BACKUP"

dc exec -T db pg_restore --list < "$BACKUP"
```

### 11.2 Restauration dans une base distincte

Créer une base temporaire qui ne contient aucune donnée de production active :

```bash
dc exec -T db sh -c \
  'createdb -U "$POSTGRES_USER" cafe_fidelite_restore'
```

Restaurer la sauvegarde :

```bash
dc exec -T db sh -c '
pg_restore --exit-on-error \
  --no-owner \
  --no-privileges \
  -U "$POSTGRES_USER" \
  -d cafe_fidelite_restore
' < "$BACKUP"
```

Vérifier les tables :

```bash
dc exec -T db sh -c '
psql -U "$POSTGRES_USER" \
  -d cafe_fidelite_restore -c "\dt"
'
```

Comparer les nombres d'enregistrements des tables de production et de restauration, en tenant compte des éventuelles écritures effectuées après la sauvegarde.

La base de production n'est pas remplacée par cette procédure.

### 11.3 Limites

Les sauvegardes ne doivent jamais être publiées sur GitHub.

Une copie sécurisée hors du serveur EC2 est recommandée pour se protéger contre la perte complète de l'instance.

## 12. Automatisation

Les scripts Bash du dossier `infra/` permettent de reproduire les opérations courantes.

| Script | Fonction |
|---|---|
| bootstrap.sh | Installation de Docker et des dépendances |
| deploy.sh | Construction et démarrage de l'application |
| backup.sh | Sauvegarde PostgreSQL |
| restore.sh | Restauration dans une base distincte |

Exemples :

```bash
bash infra/bootstrap.sh
bash infra/deploy.sh
bash infra/backup.sh
bash infra/restore.sh /chemin/vers/sauvegarde.dump
```

La création initiale des ressources AWS est réalisée manuellement depuis la console. Les scripts automatisent la préparation du serveur et les opérations applicatives.

## 13. Gestion des coûts AWS

Le projet doit fonctionner sans dépense réelle, conformément aux exigences du devoir.

Un budget AWS avec notification par courriel doit être configuré.

Les crédits disponibles et leur consommation doivent être consultés régulièrement dans Billing and Cost Management.

| Indicateur | Valeur à relever |
|---|---|
| Plan AWS | [À confirmer] |
| Budget configuré | [À confirmer] |
| Alerte par courriel | [À confirmer] |
| Crédits initiaux | [À compléter] |
| Crédits restants | [À compléter] |
| Consommation quotidienne | [À compléter] |
| Dépenses réelles | [À vérifier] |

Aucune ressource supplémentaire payante ne doit être activée.

### A1 — Accessibilité publique

URL : http://http:/3.145.128.50/

L'application est accessible depuis un navigateur externe.

L'endpoint /health/ retourne le statut healthy.

![Application accessible](preuves/A1-01-application.png)

![Verification de sante](preuves/A1-02-health.png)


### A2 — Infrastructure EC2

L'application est hebergee sur une seule instance
Amazon EC2.

- Region : us-east-2 (Ohio)
- Type : t3.small
- Systeme : Ubuntu Server 24.04 LTS
- Architecture : x86_64
- Memoire : 2 Gio
- Processeurs : 2 vCPU
- Stockage : 25 Gio gp3

![Instance EC2](preuves/A2-01-instance-ec2.png)

![Configuration](preuves/A2-02-configuration-instance.png)

![Stockage EBS](preuves/A2-03-stockage-ebs.png)

![Caracteristiques serveur](preuves/A2-04-caracteristiques-serveur.png)

# Préparation du déploiement V5

## Architecture cible

La V5 cible deux instances EC2 exécutant la même image applicative derrière un Application Load Balancer.

RDS PostgreSQL remplace le conteneur PostgreSQL. Aucun conteneur PostgreSQL n'est lancé sur les instances V5.

Le fichier Compose dédié est `compose.v5.yaml`.

Cette architecture est préparée dans le dépôt et validée localement; aucune ressource AWS n'a été créée ni modifiée. Les ADR d'infrastructure 0030 à 0037 sont des propositions à confirmer par l'équipe.

## Configuration des instances

Chaque instance utilise:

- `DJANGO_SETTINGS_MODULE=config.settings.production`;
- `DATABASE_URL` vers RDS;
- `DJANGO_POSTGRES_SSLMODE=require`;
- la même `DJANGO_SECRET_KEY`;
- la même image Docker référencée par `DJANGO_IMAGE`;
- les noms publics utilisés par l'ALB et les adresses IP privées des deux cibles dans `DJANGO_ALLOWED_HOSTS`;
- les fichiers statiques inclus dans l'image;
- `DJANGO_RUN_MIGRATIONS=0`.

Les sessions Django utilisent la base RDS partagée. Les caches locaux ne servent pas de source de données métier.

Le registre et les identifiants de publication sont à choisir et configurer par l'équipe. Construire l'image une seule fois, la publier avec un tag immuable, puis configurer la même valeur `DJANGO_IMAGE` sur les deux instances.

## Migrations centralisées

Les migrations ne sont pas exécutées au démarrage des conteneurs V5.

`infra/migrate-v5.sh` est la commande ponctuelle prévue pour exécuter les migrations sur la base externe. Elle doit être lancée avec une configuration d'environnement explicite et validée; ne jamais y fournir les secrets de production lors d'une validation locale.

```bash
bash infra/migrate-v5.sh
```

## Ordre de déploiement

1. Sauvegarder RDS et vérifier la disponibilité de la sauvegarde.
2. Construire et vérifier l'image commune aux deux instances.
3. Exécuter `infra/migrate-v5.sh` une seule fois.
4. Mettre à jour la première instance, vérifier son healthcheck et la remettre dans l'ALB.
5. Répéter la mise à jour et la vérification pour la seconde instance.

Ne pas arrêter ni supprimer les conteneurs ou volumes V4 lors des validations locales. La commande de migration V5 n'inclut ni `down` ni suppression de volume.

## Mise à jour

1. Sauvegarder RDS.
2. Construire et vérifier l'image.
3. Exécuter les migrations une seule fois.
4. Mettre à jour la première instance.
5. Vérifier `/health/`.
6. Remettre la première instance dans l'ALB.
7. Répéter pour la seconde instance.

## Healthcheck

`/health/` vérifie une requête SQL simple. Il retourne HTTP 200 avec une base disponible et HTTP 503 avec une base inaccessible.

Le point de contrôle utilise `transaction.non_atomic_requests`. Nginx transmet l'en-tête `Host` reçu. Pour les sondes de santé, l'ALB transmet le Host formé à partir de l'adresse IP privée de la cible et du port; `DJANGO_ALLOWED_HOSTS` doit donc inclure explicitement les deux adresses IP privées des EC2, en plus des noms publics utilisés par l'ALB. Un test local isolé a répondu HTTP 200 avec des Hosts privés représentatifs et HTTP 400 avec une IP non autorisée; ces adresses de test ne sont pas celles d'instances AWS. Aucun joker `ALLOWED_HOSTS=["*"]` n'est requis. Le réglage de TLS des cookies et du proxy reste configurable; HTTP n'offre pas le chiffrement du trafic navigateur.

## Vérifications et limites

Les contrôles locaux effectués sur Docker et PostgreSQL de test, les résultats des tests et les limites associées sont consignés dans `AI-USAGE.md`. Les validations locales ne prouvent pas le fonctionnement de RDS, de l'ALB, des groupes de sécurité ou de la disponibilité multi-instance; ces points ne pourront être vérifiés qu'après un déploiement autorisé.

### État des exigences B1 à B10

| Exigence | État vérifié |
|---|---|
| B1 — Deux EC2 avec la même image, sans PostgreSQL local | `compose.v5.yaml` prépare les services applicatifs sans base locale; les deux EC2 n'ont pas été créées ni testées. |
| B2 — ALB public | Non réalisé; aucune URL publique V5 n'est disponible. |
| B3 — Healthcheck et continuité après panne d'une instance | `/health/` a été testé localement avec PostgreSQL disponible et indisponible; l'ALB et la continuité après arrêt d'une EC2 restent à tester. |
| B4 — RDS privé et transfert sans perte | Aucun RDS ni transfert des données V4 n'a été réalisé; les comparaisons `balances` avant/après restent à faire. |
| B5 — Groupes de sécurité en chaîne | Non configurés; aucune ressource AWS n'a été créée ou modifiée. |
| B6 — Sessions et statiques sur deux instances | Le backend de session SQL et les fichiers statiques de l'image ont été vérifiés localement; la bascule réelle entre EC2 reste à tester. |
| B7 — Migrations exécutées une seule fois | Le démarrage V5 n'applique pas les migrations et `infra/migrate-v5.sh` a été testé sur une base PostgreSQL isolée; aucune migration AWS n'a été exécutée. |
| B8 — Sauvegardes et restauration RDS | Non réalisé; aucune sauvegarde ou restauration RDS n'a été effectuée. |
| B9 — Aucun secret dans le dépôt | `.env` est ignoré et non suivi; le contrôle de clés privées passe. Les valeurs d'exemple sont fictives. |
| B10 — Vidéo et preuve de continuité lors de l'arrêt d'une instance | Non réalisé; aucune vidéo ni démonstration de panne EC2 n'a été produite. |

## Sauvegarde RDS

Activer les sauvegardes automatisées RDS et une période de rétention adaptée au budget.

Tester au moins une restauration ponctuelle dans une base temporaire, vérifier les soldes avec `balances`, puis supprimer immédiatement l'instance temporaire.