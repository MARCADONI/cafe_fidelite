Utilisation de l'intelligence artificielle générative
Outil utilisé
Dans le cadre de ce projet, nous avons utilisé ChatGPT d'OpenAI comme outil d'assistance à la conception, au développement, au débogage et à la documentation.

L'intelligence artificielle a été utilisée comme outil d'accompagnement et d'explication pendant le développement du projet.
Utilisations principales
1. Compréhension du sujet
ChatGPT a été utilisé pour nous aider à analyser les exigences du devoir et à identifier les principales fonctionnalités à développer :
- gestion des clients ;
- enregistrement des achats ;
- programme de fidélité ;
- gestion des récompenses ;
- cartes prépayées.
L'outil a également été utilisé pour réfléchir aux zones de conception laissées ouvertes dans l'énoncé.
2. Conception du modèle de données
ChatGPT a été utilisé pour nous assister dans la définition des principales entités :
- Client ;
- Fidelite ;
- Achat ;
- CartePrepayee.
L'outil nous a également aidés à réfléchir aux relations entre ces entités et à produire une représentation du diagramme entité-relation.

Les décisions de conception retenues ont ensuite été intégrées dans docs/conception.md.
3. Architecture de l'application
ChatGPT a été utilisé pour discuter de l'organisation du projet Django et de la séparation entre :
views.py
services.py
models.py
templates
Une attention particulière a été portée à la séparation entre la gestion des requêtes HTTP et la logique métier.

La logique de fidélité et de cartes prépayées a ainsi été regroupée dans services.py.
4. Assistance à l'implémentation
ChatGPT a fourni des explications et des propositions de code pour plusieurs fonctionnalités, notamment :
- les modèles Django ;
- la configuration de Django Admin ;
- les formulaires ;
- la recherche et la création des clients ;
- l'enregistrement des achats ;
- le calcul de la progression de fidélité ;
- la création et l'utilisation des récompenses ;
- l'émission des cartes prépayées ;
- l'utilisation des cafés disponibles sur les cartes prépayées.
Le code proposé a été intégré progressivement et testé dans l'environnement de développement.
5. Débogage
ChatGPT a également été utilisé pour aider à comprendre et résoudre certaines erreurs rencontrées pendant le développement.

Parmi les problèmes examinés :
- configuration de Cookiecutter Django ;
- configuration de SQLite ;
- migrations Django ;
- configuration d'une application Django ;
- emplacement des templates ;
- erreurs d'indentation Python ;
- erreurs ou avertissements dans les templates HTML/CSS.
Les corrections ont été testées avec les outils Django, notamment :
python manage.py check
ainsi qu'en utilisant directement les fonctionnalités de l'application.
6. Documentation
ChatGPT a été utilisé comme assistance à la rédaction et à l'organisation de la documentation du projet, notamment :
- README.md ;
- docs/conception.md ;
- AI-USAGE.md.
La documentation de conception décrit les décisions retenues ainsi que leur relation avec certains principes étudiés dans le cours.
Exemples de questions et demandes faites à l'IA
Les interactions avec l'IA ont notamment porté sur des demandes similaires aux suivantes :
Comment structurer le projet Django afin qu'il puisse évoluer au cours des prochains devoirs ?

Comment représenter les relations entre Client, Fidelite, Achat et CartePrepayee ?

Où devrait être placée la logique métier du programme de fidélité ?

Comment enregistrer une récompense après 10 achats payants ?

Comment permettre l'utilisation d'une récompense sans augmenter la progression de fidélité ?

Comment gérer une carte prépayée contenant 11 cafés ?

Comment séparer la logique métier des vues Django ?

Comment corriger une erreur d'indentation ou de configuration Django ?

Vérification et responsabilité
Les propositions produites avec l'aide de l'intelligence artificielle ont été intégrées progressivement au projet.

Les fonctionnalités ont été vérifiées manuellement pendant le développement, notamment :
- création d'un client ;
- recherche d'un client ;
- refus d'un numéro de téléphone déjà utilisé ;
- enregistrement d'achats payants ;
- progression de fidélité de 0 à 10 ;
- création d'une récompense après 10 achats ;
- utilisation d'une récompense ;
- émission d'une carte prépayée de 11 cafés ;
- diminution du nombre de cafés disponibles ;
- désactivation d'une carte arrivée à zéro ;
- vérification de l'historique dans Django Admin.
L'utilisation de l'intelligence artificielle ne remplace donc pas la vérification du fonctionnement de l'application par les membres de l'équipe.
Utilisation de l'intelligence artificielle — Devoir 2
1. Contexte
Dans le cadre du Devoir 2 du cours 8INF228 — Adaptation et qualité des applications, nous avons continué à utiliser ChatGPT d'OpenAI comme outil d'assistance au développement et à l'évolution de Café Fidélité.

L'utilisation de cet outil a principalement concerné la compréhension des nouvelles exigences, la conception des fonctionnalités, l'implémentation, le débogage, les tests et la documentation.
2. Analyse des nouvelles exigences
ChatGPT a été utilisé pour analyser les six nouvelles demandes :
- Annulation des transactions.
- Production de rapports statistiques.
- Modification des règles de fidélité.
- Effacement des renseignements personnels.
- Fusion des fiches clients.
- Gestion des employés et des permissions.
L'outil a contribué à identifier les impacts de ces fonctionnalités sur les modèles existants, les services métier et les interfaces Django.
3. Assistance à la conception
ChatGPT a participé à la réflexion sur plusieurs décisions d'architecture, notamment :
- La conservation des compteurs et de l'historique des transactions.
- La gestion des effets des annulations.
- La préservation des données lors des migrations.
- La séparation entre les opérations métier et les contrôles d'accès.
- La traçabilité des modifications sensibles.
L'outil a également aidé à structurer les documents ADR et à expliciter les avantages, les inconvénients et les compromis des décisions retenues.
4. Assistance à l'implémentation
ChatGPT a fourni des explications et des propositions de code pour faire évoluer l'application Django.

Les principales fonctionnalités concernées sont :
Annulations
Assistance à la conception et à l'implémentation des mécanismes d'annulation des achats payants, des récompenses et des opérations liées aux cartes prépayées.
Règles de fidélité
Assistance à la gestion des seuils de fidélité configurables et de leur application aux transactions.
Gestion des clients
Assistance à la mise en œuvre de la fusion des fiches clients et de l'anonymisation des renseignements personnels.
Sécurité
Assistance à l'utilisation de l'authentification Django et des groupes d'utilisateurs pour protéger les fonctionnalités réservées aux gérants.
Traçabilité
Assistance à l'intégration des modèles MouvementFidelite et JournalAudit.
5. Assistance aux tests automatisés
ChatGPT a été utilisé pour proposer des scénarios de tests Django couvrant notamment :
- Les opérations de fidélité.
- Les annulations et leurs conséquences.
- La fusion des clients.
- L'anonymisation.
- Les contrôles d'accès.
- Le journal d'audit.
L'outil a également été utilisé pour analyser les messages d'erreur produits lors de l'exécution des tests.

La suite de tests comportait 64 tests lors de la dernière exécution connue. La réussite complète de cette suite reste à confirmer après les corrections.
6. Débogage et limites rencontrées
L'assistance de ChatGPT a été utile pour identifier certaines erreurs, mais les propositions générées n'étaient pas toujours directement adaptées au code existant.

Par exemple, des difficultés ont été rencontrées avec :
- Des références à des variables non définies.
- Des propositions utilisant des noms de champs différents de ceux des modèles Django existants.
- Des problèmes d'indentation dans les fichiers Python.
- La préparation des données nécessaires à certains tests.
Ces situations ont montré la nécessité de confronter les propositions de l'IA au code réel et aux résultats des tests.
7. Assistance à la documentation
ChatGPT a contribué à la préparation et à la mise à jour des documents suivants :
- README.md.
- docs/conception.md.
- docs/migration.md.
- Le document de rétrospective.
- Les sept décisions d'architecture du dossier docs/ADR/.
- AI-USAGE.md.
Cette assistance a notamment permis de structurer les explications, de présenter les décisions techniques et d'identifier les éléments restant à vérifier.
8. Exemples de demandes adressées à ChatGPT
Les échanges ont notamment porté sur des questions telles que :
Comment annuler une transaction sans perdre son historique ?

Comment conserver la cohérence des compteurs de fidélité après une annulation ?

Comment fusionner deux comptes clients tout en préservant leurs avantages ?

Comment anonymiser les renseignements personnels sans supprimer les statistiques historiques ?

Comment protéger une interface Django pour qu'elle soit accessible uniquement aux gérants ?

Comment enregistrer les opérations sensibles dans un journal d'audit ?

Comment organiser et exécuter les tests automatisés Django ?

Comment documenter les décisions d'architecture et les migrations du projet ?

9. Vérification et responsabilité
Les propositions de l'intelligence artificielle ont servi de support au développement.

Le code et les recommandations ont été intégrés progressivement dans le projet, puis examinés à l'aide des outils Django et des tests disponibles.

Les membres de l'équipe demeurent responsables des décisions retenues, de la validation du comportement de l'application et du contenu remis dans le cadre du devoir.

L'intelligence artificielle a constitué un outil d'assistance, et non une garantie de correction ou de conformité aux exigences.
Devoir 3 — Utilisation de l'intelligence artificielle
1. Outil et contexte
Nous avons utilisé ChatGPT (OpenAI) pour accompagner l'évolution de Café Fidélité V2 vers V3 dans le cadre du cours 8INF228. L'assistance a porté sur l'analyse, les décisions d'architecture, la production de propositions de code et de commandes, le débogage, les tests et la documentation. Certains blocs de code et documents ont été générés par l'IA, puis intégrés ou adaptés progressivement au projet.
2. Analyse des exigences et décisions architecturales
ChatGPT nous a aidés à analyser les exigences multisites et les contraintes de déploiement, à identifier les zones grises et à formuler les compromis dans les ADR 0008 à 0014. Les échanges ont notamment porté sur la sélection de la succursale active, les affectations des employés, la fidélité globale, les permissions du propriétaire et des gérants, l'attribution des transactions aux succursales, les rapports locaux et globaux, les migrations au démarrage et les fichiers statiques.
3. Développement des modèles, services, vues et permissions
L'IA a proposé du code et des modifications pour les modèles Succursale et AffectationSuccursale, les relations des transactions avec les succursales et les migrations 0012 à 0016. Elle a également contribué à l'adaptation de services.py, à la création de services_succursales.py, aux vues, formulaires, templates et à Django Admin.

Les propositions ont couvert la validation des accès côté serveur, la sélection du café actif, les achats et annulations, les soldes partagés, les rapports et les opérations globales réservées au propriétaire. ChatGPT a aussi aidé à préparer les commandes balances et seed_demo_v3.
4. Génération et correction des tests
ChatGPT a proposé des scénarios et du code de tests pour préserver les fonctionnalités V2 et vérifier les nouvelles règles multisites : accès aux succursales, refus des opérations non autorisées, partage des soldes, annulations et rapports. L'outil a aidé à analyser les erreurs d'exécution et à adapter les tests aux modèles et services réels.

Une exécution sous SQLite a confirmé 94 tests réussis en 7,968 secondes. L'IA a également proposé les commandes de tests PostgreSQL et les scénarios manuels de démonstration. Leur réussite ne doit pas être déclarée sans résultats d'exécution correspondants.
5. Configuration Docker et production locale
L'assistance a concerné le Dockerfile, docker-compose.yml, .dockerignore, .env.example, les paramètres Django de production, docker/entrypoint.sh et nginx/default.conf. ChatGPT a proposé la configuration de PostgreSQL, Gunicorn, Nginx et WhiteNoise, les réseaux Docker, le volume persistant, les contrôles de santé, les migrations automatiques, les journaux et la gestion des secrets par variables d'environnement.
6. Résolution des erreurs et migration des données
L'IA a aidé à diagnostiquer les difficultés liées aux dépendances Python, aux migrations Django et à l'authentification PostgreSQL. Les propositions ont notamment permis de préparer la synchronisation des identifiants de connexion, sans supprimer le volume PostgreSQL.

ChatGPT a proposé une procédure de sauvegarde SQLite V2, de migration du schéma sur une copie, d'export JSON, d'import dans une base PostgreSQL indépendante et de comparaison des données et des soldes. Il a aussi proposé des commandes de vérification de la persistance et une installation de démonstration isolée pour éviter de modifier les données historiques.

La connexion PostgreSQL, les contrôles de santé et la concordance des principaux compteurs ont été observés. La comparaison intégrale, les soldes PostgreSQL et les tests de persistance restent à confirmer à partir des sorties effectives.
7. Rédaction de la documentation
ChatGPT a contribué à la rédaction et à la révision de README.md, docs/conception.md (modèle de domaine et diagramme de déploiement), docs/retrospective-v2.md, docs/migration.md, des ADR et du présent fichier AI-USAGE.md. L'assistance a inclus la formulation des décisions, les instructions de démarrage et de migration, les comptes de démonstration et les tableaux de validation.
8. Exemples de demandes adressées à l'IA
- Comment partager les soldes de fidélité entre deux cafés tout en isolant leurs transactions ?
- Comment empêcher un gérant d'annuler une transaction d'une autre succursale ?
- Comment migrer SQLite vers PostgreSQL sans perdre les données historiques ?
- Comment configurer Docker Compose avec Nginx, Gunicorn et PostgreSQL ?
- Comment diagnostiquer une erreur d'authentification PostgreSQL ?
- Comment vérifier les tests et documenter le diagramme de déploiement ?
9. Méthode, limites et responsabilité
Le travail a été organisé par étapes, avec des propositions de l'IA, leur adaptation au code existant et l'exécution des commandes par l'équipe. Les sorties de tests et les messages d'erreur ont servi à orienter les corrections. Certaines propositions ont nécessité des ajustements, notamment pour les noms de champs, la configuration des dépendances et les identifiants PostgreSQL. Une proposition de commande ou un résultat attendu ne constitue pas une preuve de réussite.

L'équipe demeure responsable des décisions retenues, de la compréhension du code, de la protection des données et de la validation du produit livré. Les résultats non encore observés ne sont pas présentés comme validés. L'IA ne remplace ni les vérifications techniques ni la compréhension des concepts du cours.

# Utilisation de l'intelligence artificielle — Devoir 4

## 1. Contexte

Dans le cadre du devoir 4 du cours 8INF228 — Adaptation et qualité des applications, nous avons utilisé ChatGPT d'OpenAI comme outil d'assistance au déploiement de Café Fidélité sur Amazon Web Services.

L'intelligence artificielle a principalement été utilisée pour accompagner la configuration de l'infrastructure, la préparation de l'environnement de production, l'automatisation, la sécurité et la documentation technique.

## 2. Analyse des exigences

ChatGPT a été utilisé pour analyser les consignes du devoir 4 et organiser les travaux autour des exigences A1 à A9.

Cette assistance a permis de structurer les différentes étapes du déploiement et d'identifier les vérifications nécessaires avant la remise.

## 3. Assistance à la configuration AWS

L'intelligence artificielle a fourni des explications et des instructions concernant :

- La configuration du compte AWS.
- La gestion des utilisateurs IAM.
- La création d'une instance EC2.
- La configuration des groupes de sécurité.
- La connexion SSH au serveur.
- La gestion des crédits et des budgets AWS.

Les opérations dans la console AWS sont réalisées par les membres de l'équipe.

## 4. Assistance à la préparation du serveur

ChatGPT a proposé des commandes Linux pour :

- Installer Docker Engine.
- Installer Docker Compose.
- Installer Git.
- Configurer un espace swap.
- Activer Docker au démarrage.
- Configurer l'authentification SSH vers GitHub.
- Récupérer le code source du projet.

## 5. Assistance au déploiement

L'intelligence artificielle a participé à la préparation du fichier compose.prod.yaml et à la configuration des variables d'environnement.

Les principales recommandations concernent :

- La conservation du fichier Docker Compose de la V3.
- L'exposition publique du proxy Nginx.
- L'isolation de PostgreSQL et de Gunicorn.
- La configuration des politiques de redémarrage.
- La génération de secrets de production.
- La vérification de la disponibilité de l'application.

## 6. Assistance à la sécurité

ChatGPT a proposé des mesures permettant de distinguer les environnements de développement et de production.

Ces mesures comprennent la protection du fichier .env, le remplacement des mots de passe publics de démonstration, la restriction des accès réseau et la protection des sauvegardes.

L'intelligence artificielle a également contribué à identifier les limites de sécurité liées à l'utilisation du protocole HTTP sans chiffrement TLS.

## 7. Assistance à l'automatisation

ChatGPT a généré des propositions de scripts Bash pour automatiser les opérations suivantes :

- Installation des dépendances du serveur.
- Construction et démarrage des conteneurs.
- Sauvegarde de la base PostgreSQL.
- Restauration dans une base distincte.

Les scripts proposés sont intégrés au dossier infra après vérification par l'équipe.

## 8. Assistance aux vérifications

L'intelligence artificielle a proposé des procédures permettant de vérifier :

- L'accessibilité de l'application.
- L'état des conteneurs.
- La configuration Django de production.
- Les politiques de redémarrage.
- La persistance des données.
- La sauvegarde et la restauration PostgreSQL.
- Les règles de sécurité AWS.
- Le suivi des crédits.

Les résultats doivent provenir des commandes réellement exécutées et des observations effectuées dans la console AWS.

## 9. Assistance à la documentation

ChatGPT a contribué à la rédaction et à la structuration des documents suivants :

- README.md.
- docs/deploiement.md.
- docs/conception.md.
- Les ADR 0015 à 0021.
- La présente déclaration d'utilisation de l'intelligence artificielle.

L'intelligence artificielle a également proposé un diagramme de déploiement représentant les différents composants de l'infrastructure AWS.

## 10. Décisions architecturales

L'intelligence artificielle a accompagné la réflexion concernant :

- L'utilisation d'une seule instance EC2.
- La construction des images directement sur le serveur.
- L'utilisation d'une surcharge Docker Compose.
- La gestion des secrets de production.
- Le redémarrage automatique.
- La stratégie de sauvegarde et de restauration.
- Le report du nom de domaine et du HTTPS.

Ces propositions ont servi de support aux décisions techniques du projet.

## Devoir 5 — refus argumentés

### 1. HTTPS différé

Nous avons refusé d'ajouter HTTPS dans cette livraison. Le devoir 5 ne rend pas HTTPS obligatoire, et l'architecture HTTP existante peut être conservée tant que les limites sont documentées.

Nous conservons les paramètres Django configurables liés à SSL, aux cookies sécurisés et à HSTS. Cette décision ne prétend pas que HTTP assure les mêmes garanties qu'une configuration TLS.

Raison du refus : éviter une modification d'infrastructure hors périmètre pendant la mise en place des promotions et de la montée en charge.

### 2. Modification des hooks Python

Nous avons refusé de modifier immédiatement la version Python utilisée par les hooks pre-commit.

La configuration existante sera testée avant toute adaptation. Aucun échec réel démontrant une incompatibilité avec Python 3.14 n'a été constaté pendant cette préparation.

Raison du refus : ne pas introduire une modification sans preuve de nécessité.

### 3. Hook personnalisé de migrations

Nous avons refusé un hook Git personnalisé pour empêcher toute modification des migrations.

Nous préférons une vérification CI simple des migrations livrées dans l'étiquette `v4.0.0`. Cette vérification permettra de détecter toute suppression ou réécriture avant l'ajout des nouvelles migrations de la V5.

Raison du refus : privilégier une règle vérifiable en continu avec une portée claire, sans mécanisme local susceptible d'être contourné ou mal configuré.

## 11. Limites et responsabilité

Les réponses générées par l'intelligence artificielle peuvent contenir des erreurs ou des instructions nécessitant une adaptation à l'environnement réel.

Les membres de l'équipe demeurent responsables de la compréhension du code, de l'exécution des commandes, de la vérification des configurations et de la validation des résultats.

Les captures d'écran et les preuves de fonctionnement doivent correspondre à des observations réelles.

L'intelligence artificielle ne remplace pas les vérifications techniques effectuées sur l'infrastructure AWS.

## 12. Conclusion

L'utilisation de ChatGPT a permis de structurer la démarche de déploiement, de proposer des solutions techniques et de faciliter la rédaction de la documentation.

L'objectif de cette utilisation est d'accompagner la réalisation du devoir tout en permettant aux membres de l'équipe de comprendre les décisions architecturales et les mécanismes de déploiement utilisés.