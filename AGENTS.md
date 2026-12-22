# AGENTS.md — Café Fidélité

## 1. Contexte du projet

Projet universitaire UQAC — 8INF228, Adaptation et qualité des applications.

Version en cours : V5 — Promotions et montée en charge.

Les exigences officielles sont disponibles dans `devoir5.md`.

Toutes les fonctionnalités des versions précédentes doivent rester fonctionnelles.

## 2. Architecture existante

Le projet est un monolithe Django utilisant PostgreSQL en production.

Fichiers de référence :

- `cafe_fidelite/loyalty/models.py` : modèles métier.
- `cafe_fidelite/loyalty/services.py` : règles d'affaires et opérations transactionnelles.
- `cafe_fidelite/loyalty/services_succursales.py` : rôles, permissions et accès aux succursales.
- `cafe_fidelite/loyalty/rapports.py` : rapports statistiques.
- `cafe_fidelite/loyalty/views.py` : vues et orchestration.
- `cafe_fidelite/loyalty/tests.py` : tests métier.
- `cafe_fidelite/users/` : gestion des utilisateurs.
- `config/settings/` : configuration Django.
- `docs/adr/` : décisions architecturales.
- `docs/conception.md` : documentation de conception.
- `docs/deploiement.md` : documentation de déploiement.

## 3. Règles de développement

- Respecter les principes SOLID et la séparation des responsabilités.
- Conserver les règles métier dans la couche services.
- Ne pas déplacer les règles métier dans les vues, les formulaires ou les templates.
- Réutiliser les services existants avant d'introduire de nouvelles abstractions.
- Éviter la duplication de code.
- Privilégier des modifications simples, ciblées et testables.
- Ne pas introduire de dépendance supplémentaire sans justification et autorisation.
- Respecter les conventions de nommage existantes.
- Ne pas effectuer de refactorisation sans rapport avec la tâche demandée.

## 4. Règles métier de fidélité

- Le point d'entrée des achats payants est `enregistrer_achat_payant`.
- Préserver la gestion des étampes, des récompenses et des dettes.
- Préserver les cartes prépayées et leurs règles de consommation.
- Préserver les mécanismes d'annulation, de fusion et d'anonymisation.
- Les effets d'une transaction doivent rester traçables.
- Une modification ultérieure des règles ou promotions ne doit pas modifier les effets historiques d'un achat.
- Préserver les transactions atomiques et les verrouillages nécessaires à la cohérence des soldes.
- Ne jamais décider seul d'une zone grise du devoir.

## 4.1 Décisions validées pour les promotions V5

- Les promotions ne se cumulent pas : appliquer celle qui offre le plus d'étampes.
- En cas d'égalité du nombre d'étampes, la promotion locale est prioritaire à la promotion globale.
- Si plusieurs promotions ont la même portée et le même nombre d'étampes, utiliser un identifiant stable déterministe.
- Les créations rétroactives sont interdites.
- Une promotion active peut être modifiée uniquement pour les achats futurs.
- Une promotion peut être terminée avant sa date de fin.
- Les étampes promotionnelles sont attribuées uniquement aux achats payants.
- Chaque achat doit conserver la promotion appliquée, le multiplicateur retenu et les étampes bonus effectivement attribuées.
- Une annulation doit annuler tous les effets historiques de l'achat promotionnel, notamment les étampes, récompenses générées et dettes selon le mécanisme existant.
- Les rapports comptabilisent le nombre net d'étampes bonus, hors achats annulés.
- Un gérant ne peut gérer que les promotions de sa succursale.
- Un propriétaire peut gérer les promotions locales de toute succursale ou les promotions globales.
- Le fuseau de référence est `America/Toronto`.
- Les périodes promotionnelles sont inclusives, avec une décision documentée pour les frontières temporelles.

La zone grise restante ne doit pas être tranchée par l'agent. Toute règle non explicitement validée ci-dessus nécessite une question au responsable humain et une ADR.

## 5. Rôles et permissions

Respecter les groupes métier existants :

- Barista.
- Gerant.
- Proprietaire.

Réutiliser les mécanismes de contrôle d'accès de `services_succursales.py`.

Les permissions doivent être vérifiées côté serveur, et pas uniquement par le masquage des boutons dans l'interface.

Un gérant ne doit jamais pouvoir accéder aux données administratives d'une autre succursale sans autorisation.

## 6. Migrations et données

- Ne jamais réécrire, supprimer ou renuméroter une migration déjà livrée.
- Créer de nouvelles migrations pour les évolutions du modèle.
- Préserver les données historiques.
- Ne jamais supprimer une base de données sans autorisation explicite.
- Ne jamais réinitialiser les comptes ou les données de production.
- Ne jamais exécuter `seed_demo_v3` en production.
- En V5, les migrations de production doivent être exécutées une seule fois par déploiement.

## 7. Tests et qualité

Commandes de référence :

```bash
uv sync --locked
uv run pytest
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
```

Pour les tests métier ciblés :

```bash
uv run python manage.py test cafe_fidelite.loyalty.tests --settings=config.settings.local
```

Pour la suite PostgreSQL, configurer `TEST_DATABASE_URL` vers une base isolée réservée aux tests, puis exécuter :

```bash
uv run pytest --ds=config.settings.postgres_test
```

Cette configuration ne doit jamais pointer vers une base de production. La suite SQLite reste disponible avec `uv run pytest`.

Règles :

- Les tests existants doivent continuer de passer.
- Ajouter au minimum un test par demande du devoir.
- Ajouter un test par zone grise validée.
- Tester les permissions positives et négatives.
- Tester les annulations et les effets historiques.
- Vérifier les opérations concurrentes pertinentes avec PostgreSQL.
- Ne jamais supprimer ou affaiblir un test uniquement pour obtenir un résultat positif.
- Ne jamais annoncer qu'un test passe sans l'avoir exécuté.
- Distinguer les résultats SQLite des résultats PostgreSQL.
- Exécuter les tests métier ciblés sur PostgreSQL avant de les considérer comme validation de production.
- Vérifier dans le pipeline que les migrations livrées dans l'étiquette `v4.0.0` sont toujours présentes et non modifiées.
- Toute nouvelle migration doit être créée, testée sur PostgreSQL et revue avant exécution en production.

## 8. Sécurité

- Ne jamais lire ou afficher inutilement les valeurs des secrets.
- Ne jamais versionner `.env`, mots de passe, clés privées SSH ou identifiants AWS.
- Utiliser uniquement des valeurs fictives dans `.env.example`.
- Ne jamais désactiver les protections CSRF ou les contrôles de permissions pour contourner une erreur.
- Ne jamais modifier les ressources AWS sans autorisation.
- Ne jamais exposer directement PostgreSQL à Internet.
- Ne jamais effectuer d'opération susceptible d'engendrer des coûts AWS sans validation.

## 9. Infrastructure V5

L'architecture cible comprend :

- Deux instances EC2 exécutant la même version de l'application.
- Un Application Load Balancer comme point d'entrée public.
- Une base RDS PostgreSQL privée.
- Des sessions partagées via la base de données.
- Des fichiers statiques identiques sur les deux instances.
- Un healthcheck vérifiant réellement l'accès à la base.
- Une procédure unique d'exécution des migrations.
- Une configuration cohérente sur les deux instances.

Ne pas introduire Kubernetes, Auto Scaling, NAT Gateway ou RDS Multi-AZ.

## 10. Workflow de collaboration

Avant chaque tâche :

1. Lire ce fichier et les exigences concernées.
2. Examiner les ADR existants.
3. Identifier les fichiers concernés.
4. Présenter un plan d'intervention.
5. Signaler les ambiguïtés et attendre leur validation.

Après chaque intervention :

1. Présenter les fichiers modifiés.
2. Résumer les modifications.
3. Présenter les tests exécutés et leurs résultats réels.
4. Signaler les risques et limitations.
5. Fournir les éléments nécessaires à la revue du diff.
6. Attendre la validation humaine avant de poursuivre.

Ne jamais effectuer automatiquement un commit, un push, une fusion, un tag ou un déploiement.

## 11. Documentation

Maintenir la cohérence entre le code et :

- README.md
- AI-USAGE.md
- docs/conception.md
- docs/deploiement.md
- docs/adr/

Les décisions métier appartiennent au responsable humain du projet.

Ne jamais inventer une décision, une preuve, un résultat de test, une revue de code ou une proposition refusée dans AI-USAGE.md.


### Résultats de l'analyse initiale

Les éléments ci-dessous décrivent l'état observé pendant l'analyse initiale de V4. Ils sont historiques et ne décrivent pas la configuration V5 actuelle.

L'agent a identifié les éléments suivants :

- La règle d'attribution des étampes est centralisée dans enregistrer_achat_payant.
- Les effets historiques des achats sont conservés pour permettre les annulations.
- Les sessions Django utilisent par défaut la base de données.
- Les migrations sont actuellement exécutées au démarrage des conteneurs applicatifs.
- Les tests du pipeline semblent utiliser SQLite malgré la présence d'un service PostgreSQL.

Depuis cette analyse, la CI est configurée pour PostgreSQL et les migrations V5 sont exécutées explicitement une seule fois par déploiement. La configuration V4 et le démarrage local restent documentés séparément.

Nous avons décidé de conserver l'architecture métier existante et de privilégier une évolution progressive plutôt qu'une réécriture complète.

L'analyse a été réalisée en lecture seule. Aucun fichier n'a été modifié par l'agent et aucun test n'a été exécuté pendant cette intervention.

### Deuxième intervention — Encadrement de l'agent

Nous avons préparé un fichier AGENTS.md contenant des consignes spécifiques à Café Fidélité, notamment sur les règles métier, les migrations, les permissions, les tests et la protection des secrets.

Nous avons également préparé une rétrospective de la V4 afin d'identifier les améliorations nécessaires avant de commencer le développement de la V5.
