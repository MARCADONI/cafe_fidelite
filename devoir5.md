# Devoir 5

### 8INF228 — Adaptation et qualité des applications
### Système de fidélité pour un café · version 5 — promotions et montée en charge

| | |
|---|---|
| **Pondération** | 10 % de la note finale |
| **Équipes** | Les mêmes qu'aux devoirs précédents — c'est le même dépôt |
| **Remise** | Dépôt GitHub, *tag* `v5.x.y`, et une remise Moodle |
| **Échéance** | 22 décembre, 23 h 59 |
| **IA générative** | **Obligatoire**, et **évaluée** |

---

## 1. Mise en situation

Le deuxième café a ouvert. Les deux cafés roulent sur votre serveur, et le patron a pris goût aux chiffres.

> « Le mardi, c'est mort. Je veux des étampes doubles le mardi, partout. Pis quand j'ouvre un café, je veux une semaine d'étampes doubles juste dans ce café-là. Et je veux pouvoir en partir d'autres moi-même, sans t'appeler. Ah, pis à la fin du mois, je veux savoir combien ça m'a coûté. »

Et une deuxième chose, moins drôle :

> « Samedi matin, c'était super lent au comptoir. Pis le serveur a planté jeudi : les deux cafés ont été vingt minutes sans système. Ça peut pas arriver dans le temps des Fêtes. »

Un seul serveur, c'est un seul point de panne. Pour ce dernier devoir, votre application passe à **deux serveurs**, derrière un **équilibreur de charge**, avec une **base de données gérée**.

*Quelques questions pour commencer :*

- *Dans votre code, où vit la règle « une étampe par achat » ? Combien d'endroits faudra-t-il toucher pour qu'elle devienne « deux le mardi » ?*
- *Qu'est-ce qui, dans votre D4, suppose qu'il n'y a qu'un seul serveur ? La base de données dans un conteneur, les fichiers sur le disque, les migrations au démarrage, les sessions ?*

---

## 2. La demande du patron : les promotions

Tout ce qui fonctionnait en v4 — y compris les demandes des devoirs 2 et 3 — doit continuer de fonctionner.

Comme toujours, chaque demande contient au moins une **zone grise**, en italique. Vous tranchez, et vous justifiez dans un ADR.

### 2.1 Des promotions, sans modifier le code

- Un **gérant** peut créer une promotion **pour son café** ; le **propriétaire**, pour un café ou pour **tout le réseau**.
- Au minimum, deux sortes de promotions :
  - **sur une période** : du … au …, chaque achat donne N étampes au lieu d'une (par exemple, la semaine d'ouverture du nouveau café) ;
  - **récurrente** : un jour de la semaine, chaque achat donne N étampes (par exemple, le mardi, partout).
- Une promotion peut être **terminée avant sa date de fin**.
- Ajouter une promotion, la modifier ou la terminer ne demande **aucune modification du code**.

*Le mardi de la semaine d'ouverture du nouveau café, un achat donne-t-il 2 étampes, 3, ou 4 ? Une promotion créée aujourd'hui peut-elle commencer hier ? Peut-on modifier une promotion déjà en cours ? Il s'agit du genre de comportements que vous devez documenter.*

### 2.2 Les promotions et les règles existantes

- Les étampes données par une promotion comptent comme les autres pour le café gratuit (devoir 2).
- Chaque transaction garde la trace de la **promotion appliquée**, s'il y en a une.

*Un café tiré d'une carte prépayée donne-t-il des étampes bonus ? Et si on annule (devoir 2) un achat fait pendant une promotion, que deviennent ses étampes bonus — surtout si elles ont déjà donné un café gratuit ? Il s'agit du genre de comportement que vous devez documenter.*

### 2.3 Combien ça coûte

> « À la fin du mois, je veux savoir combien de cafés gratuits mes promotions m'ont coûté. »

- Pour une période et un café (ou le réseau) : pour chaque promotion, le nombre d'**étampes bonus** données.
- Un gérant ne voit que son café ; le propriétaire voit tout (devoir 3).

*Combien de cafés gratuits une promotion a-t-elle « coûté », si les étampes bonus se mélangent aux étampes normales sur la même carte ?*

### 2.4 Hors périmètre

> **Toujours aucun paiement. Toujours pas d'accès client.**

- Pas de promotion en dollars ni en rabais : on parle d'**étampes**, seulement.
- Pas de courriel, pas de texto, pas de publicité aux clients.

---

## 3. Construire avec un agent d'IA — obligatoire et évalué

Pour ce devoir, vous **devez** travailler avec un agent d'IA capable de lire et de modifier votre dépôt (Claude Code, GitHub Copilot en mode agent, Cursor, Codex, ou un équivalent). L'outil est libre. **Ce qui est évalué, c'est la façon dont vous l'avez dirigé** — pas la quantité de code qu'il a écrit.

### 3.1 Les consignes du projet

- Un fichier de consignes à la racine du dépôt, **versionné**, que votre agent relit à chaque session : `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md` ou l'équivalent de votre outil.
- Il contient des règles **propres à votre projet** — pas un gabarit générique : où vivent les règles d'affaires, comment lancer les tests, ce que l'agent ne doit jamais faire (par exemple : réécrire une migration livrée, mettre un secret dans le dépôt, trancher une zone grise à votre place).
- Une règle que l'agent **ne doit jamais** enfreindre peut aussi être imposée par la machine (permission, *hook*, vérification du pipeline). C'est valorisé.

Au minimum : la lecture des besoins et des zones grises, vos décisions, le plan, l'implémentation, **et une revue du code généré**.

### 3.2 La revue du code généré

Au moins **une revue documentée** (dans le journal) : vous relisez ce que l'agent a écrit — le diff, pas seulement le résultat — avec les critères du cours. Ce que vous avez trouvé, et ce que vous avez fait corriger.

### 3.3 `AI-USAGE.md` — section « Devoir 5 »

Comme aux devoirs précédents, des propositions de l'agent que vous n'avez pas acceptées.

*Quelle décision avez-vous refusé de laisser à l'agent ? Laquelle lui avez-vous laissée, et le regrettez-vous ?*

---

## 4. Deux serveurs, un équilibreur de charge, une base de ddonnée gérée

Votre déploiement du D4 devient :

```
                      Internet
                         │
              ┌──────────▼───────────┐
              │  Application Load    │   the only public entry point
              │  Balancer (ALB)      │
              └─────┬──────────┬─────┘
                    │          │
            ┌───────▼───┐  ┌───▼───────┐
            │  EC2 #1   │  │  EC2 #2   │   your application, same image,
            │  (app)    │  │  (app)    │   no database inside
            └───────┬───┘  └───┬───────┘
                    └────┬─────┘
              ┌──────────▼──────────┐
              │  RDS PostgreSQL     │   managed, not public,
              │                     │   automated backups
              └─────────────────────┘
```

> ⚠️ **Ne touchez pas à votre déploiement du D4 avant l'annonce de sa correction sur Moodle** (✏️ prévue au plus tard le 7 décembre). D'ici là, commencez par les promotions, en local. Ensuite, le déploiement du D4 devient celui du D5.

### 4.1 Exigences

| # | Exigence |
|---|---|
| **B1** | **Deux instances EC2** de type admissible au plan gratuit, qui font tourner **la même version** de votre application. PostgreSQL n'est plus dans vos conteneurs. |
| **B2** | Un **Application Load Balancer** devant les deux instances. Son adresse (ou votre domaine qui pointe vers lui) est l'**URL** de votre application, **jusqu'au 22 décembre au minimum**. |
| **B3** | Une **vérification de santé (healthcheck de DevOps)** de l'équilibreur qui teste vraiment l'application (une URL qui touche la base de donnée). **Si une instance s'arrête, l'application continue de répondre**. |
| **B4** | Une base **RDS PostgreSQL** (`db.t4g.micro` ou `db.t3.micro`), **non accessible publiquement**. Vos données du D4 y sont transférées **sans perte** : `balances` avant et après. |
| **B5** | Les **groupes de sécurité en chaîne** : Internet → équilibreur (80, et 443 si HTTPS) ; équilibreur → instances (le port de l'application seulement) ; instances → base (5432 seulement). SSH limité à votre adresse, ou fermé. Rien d'autre. |
| **B6** | Une personne connectée **le reste** quand l'équilibreur l'envoie sur l'autre instance. Les fichiers statiques s'affichent, quelle que soit l'instance. |
| **B7** | Les **migrations** s'appliquent **une seule fois** par déploiement, pas en même temps par les deux instances. Documentez comment. |
| **B8** | Des **sauvegardes automatisées** de RDS, et **une restauration testée** (par exemple à un instant donné, dans une nouvelle instance que vous supprimez ensuite). |
| **B9** | **Aucun secret dans le dépôt** — le mot de passe de RDS non plus. |
| **B10** | Une vidéo ou plusieurs vidéos, comme dans le devoir 4, où vous me présenter votre votre implémentation. Vos n'avez pas à faire une vidéo du déploiement, mais d,e me montrer qe vos avez correctement fait le travail pour les demandes, ainsi quue d'arrêter une instance et de me prouver que votre site est toujourss accesssible. |

*Le D4 avait un `.env` sur une seule machine. Maintenant, il y en a deux : comment garantissez-vous qu'elles ont la même configuration ? Et le jour où vous déployez une nouvelle version, les deux instances changent-elles en même temps, ou l'une après l'autre ?*

### 4.2 Hors périmètre

- Pas de mise à l'échelle automatique (*Auto Scaling*), pas de Kubernetes, pas de plusieurs régions.
- Pas de RDS *Multi-AZ*, pas de réplique en lecture, pas de partitionnement (*sharding*) — mais si vous vous demandez ce qu'il faudrait le jour où il y aura dix cafés, écrivez-le dans votre documentation.
- Terraform et l'automatisation restent **facultatifs**, et toujours valorisés.

---

## 5. Livrables de conception et de qualité

### 5.1 La rétrospective du D4 — `docs/retrospective-v4.md`

Une demi-page, à écrire **avant** de commencer. Notée sur la **lucidité**.

### 5.2 Les ADR — `docs/adr/`

- Un ADR par zone grise.
- Un ADR par décision d'infrastructure importante (au minimum : comment les migrations s'appliquent une seule fois ; comment les deux instances reçoivent la même configuration).

### 5.3 La conception et le déploiement

- `docs/conception.md` : le modèle avec les promotions ; où vit la règle de calcul des étampes.
- `docs/deploiement.md` : le **diagramme de déploiement** v5, la procédure pour refaire **tout** le déploiement à partir de zéro, la procédure de **mise à jour** (une nouvelle version sur les deux instances), et la section « Vérification » avec vos preuves.

### 5.4 Les tests

- Les tests existants passent toujours.
- **Au moins un test par demande**, et un test par zone grise tranchée.

---

## 6. Coût : toujours rien — mais surveillez

Deux instances, un équilibreur et une base gérée consomment davantage que le D4. Ordre de grandeur, en crédits : **environ 60 à 80 $ US par mois** pour l'ensemble — soit **40 à 55 $ US** jusqu'au 22 décembre.

- Faites le point **avant de commencer** : *Billing and Cost Management › Credits*. S'il vous reste moins de **60 $ US**, gagnez les crédits des activités du guide AWS ou **écrivez-moi**.
- Mettez à jour votre **budget** et votre estimation dans `docs/deploiement.md`.
- Une instance RDS **restaurée** pour le test coûte tant qu'elle existe : **supprimez-la** dès la vérification faite.
- Ne créez **jamais** : une passerelle NAT, RDS Multi-AZ, une grosse instance.

*Les mêmes règles qu'au D4 s'appliquent : plan gratuit, jamais* Upgrade plan*, et si quoi que ce soit vous demande de payer, arrêtez-vous et écrivez-moi.*

---

## 7. Livraison

### 7.1 Dans le dépôt

```
root/
├── README.md                ← mis à jour : l'URL v5, les comptes de démo locaux, les tests
├── CLAUDE.md                ← (ou AGENTS.md, .github/copilot-instructions.md…)
├── AI-USAGE.md              ← section « Devoir 5 », au moins trois refus argumentés
├── .env.example             ← à jour ; aucune vraie valeur
├── docs/
│   ├── retrospective-v4.md  ← nouveau
│   ├── conception.md        ← mis à jour
│   ├── deploiement.md       ← mis à jour
│   └── adr/                 ← complété
└── src/
```

### 7.2 Par courriel

Une seule remise par équipe, avec :

    l'URL de votre application ;
    les comptes de correction : identifiants et mots de passe ;
    un lien vers vos vidéos de preuves ;
    le nom de votre étiquette v5.x.y.

### 7.3 L'étiquette

git tag -a v5.0.0 -m "Devoir 5"
git push origin v5.0.0

### 7.4 Après la correction

Gardez l'application en ligne **jusqu'à l'annonce de la fin de la correction**. Ensuite, démantelez **tout** — les deux instances, l'équilibreur, la base RDS **et ses instantanés**, les IP élastiques — en suivant votre propre procédure.
