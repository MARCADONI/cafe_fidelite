# Plan d'implementation — Promotions V5

## 1. Objectif

Ajouter des promotions configurables sans modifier les règles métier existantes ni réécrire les migrations livrées.

Ce plan ne constitue pas une autorisation d'implémentation. Il identifie les changements attendus après validation humaine.

## 2. Modifications prévues

### Modèles

- Ajouter un modèle de promotion avec au minimum :
  - portée locale ou globale;
  - succursale facultative pour une promotion locale;
  - type de période ou récurrence;
  - date de début et date de fin;
  - jour récurrent facultatif;
  - multiplicateur ou nombre d'étampes par achat;
  - état actif ou terminé;
  - dates de création, modification et terminaison;
  - créateur et éventuellement utilisateur ayant terminé la promotion.
- Ajouter à `Achat` une référence optionnelle vers la promotion appliquée, ainsi que les champs nécessaires pour tracer le multiplicateur et les étampes bonus.
- Préserver une trace des effets historiques même si la promotion est modifiée ou terminée.
- Ne pas modifier les migrations existantes. Les nouvelles migrations devront s'ajouter après `0016`.

### Services

- Centraliser dans `services.py` la recherche des promotions applicables à une succursale et une date.
- Conserver l'appel à `obtenir_regle_fidelite()` pour le seuil historique du café gratuit.
- Dans `enregistrer_achat_payant`, appliquer une seule promotion selon la priorité validée :
  1. la promotion offrant le plus d'étampes;
  2. la promotion locale en cas d'égalité;
  3. un identifiant stable pour départager les promotions restantes.
- Calculer le nombre d'étampes normales, bonus et le nombre total ajoutées.
- Conserver les effets dans `Achat` et `MouvementFidelite` dans la même transaction atomique.
- Ajouter une contrepartie métier pour les annulations, complétant `appliquer_correction_achat_simple`.
- Préparer une fonction de calcul net des étampes bonus pour les rapports.

### Formulaires

- Ajouter un formulaire de création de promotion.
- Ajouter un formulaire de modification limitée aux achats futurs.
- Ajouter une action ou un formulaire de terminaison anticipée.
- Valider côté serveur :
  - la date de début;
  - la fin après le début ou la règle de fin d'une promotion récurrente;
  - l'interdiction de rétroactivité;
  - la portée autorisée;
  - le nombre d'étampes supérieur à zéro;
  - les champs propres à chaque type de promotion.

### Vues

- Ajouter les vues réservées aux gérants et propriétaires.
- Filtrer les promotions locales selon les succursales autorisées.
- Empêcher un gérant de consulter, modifier ou terminer une promotion d'une autre succursale.
- Permettre au propriétaire de consulter une promotion locale ou globale.
- Réutiliser les décorateurs et services existants; ne pas dupliquer les contrôles dans les templates.

### Templates

- Ajouter une liste de promotions avec état, portée, période ou récurrence.
- Ajouter les formulaires de création, modification et terminaison.
- Afficher les avertissements sur les modifications actives limitées aux achats futurs.
- Ne masquer les actions que pour l'ergonomie; conserver les vérifications côté serveur.

### Rapports

- Étendre les rapports statistiques pour une période, une succursale ou le réseau.
- Exclure les achats annulés.
- Additionner les étampes bonus attribuées par promotion.
- Présenter une estimation de cafés gratuits selon les seuils historiques applicables.
- Ne pas prétendre que chaque récompense peut être attribuée exactement à une promotion.
- Filtrer les promotions comme les transactions actuelles : gérant local, propriétaire réseau ou succursale.

### Administration

- Évaluer l'adaptation de Django Admin après les formulaires métier.
- Un gérant ne doit pas recevoir d'accès administratif global.
- Toute modification sensible doit utiliser les services métier et conserver une trace.

## 3. Gestion détaillée des dettes

Le cas doit être testé avant toute implémentation.

- Un achat payant avec une dette remboursée ne donne normalement pas une étampe normale.
- L'ajout promotionnel doit être précisé selon l'état de cette dette.
- La décision suivante reste à confirmer : les étampes bonus peuvent-elles être attribuées pendant le remboursement d'une dette ou uniquement lorsque l'achat ajoute normalement des étampes disponibles.
- Une annulation doit inverser les changements enregistrés dans l'achat.
- Si une récompense générée reste disponible, elle peut être retirée puis la progression reconstruite selon les effets historiques.
- Si une récompense a déjà été consommée, l'annulation doit conserver cette consommation et créer une dette selon le mécanisme actuel.
- Les étampes bonus utilisées dans une conversion doivent être traçables, mais ne doivent pas être attribuées définitivement à une promotion lors du coût estimé.

Ces règles ne doivent pas être décidées par l'agent sans validation humaine.

## 4. Tests

Ajouter au minimum :

- Une promotion sur période active;
- Une promotion récurrente active;
- Une promotion hors période ou hors jour;
- Priorité entre deux promotions locales/globales;
- Égalité locale contre globale;
- Égalité nécessitant un identifiant stable;
- Création rétroactive refusée;
- Modification d'une promotion active sans modifier les achats historiques;
- Terminaison anticipée;
- Achat payant avec promotion;
- Achat via récompense sans étampes promotionnelles;
- Achat via carte prépayée sans étampes promotionnelles;
- Annulation d'un achat promotionnel sans récompense;
- Annulation d'un achat ayant généré une récompense encore disponible;
- Annulation d'un achat dont la récompense a déjà été consommée;
- Dette remboursée pendant une promotion;
- Changement du statut ou des bornes d'une promotion;
- Permissions positives et négatives pour gérants et propriétaires;
- Rapport net de bonus excluant les achats annulés;
- Estimation de cafés gratuits sans comptabilité exacte;
- Opérations concurrentes de soldes avec PostgreSQL.

## 5. Ordre d'implémentation proposé

1. Créer les ADR de décision métier.
2. Ajouter les migrations de modèle après revue.
3. Ajouter les modèles et contraintes d'intégrité.
4. Ajouter les services de sélection et de validation.
5. Adapter `enregistrer_achat_payant`.
6. Adapter les annulations avec les effets promotionnels historiques.
7. Ajouter les formulaires, vues et templates.
8. Ajouter les rapports et l'estimation.
9. Ajouter les tests SQLite puis PostgreSQL.
10. Revoir le diff et les migrations livrées.
11. Attendre une validation humaine avant toute modification de Docker ou AWS.

## 6. Ambiguïtés restantes

- Comment représenter exactement les dettes lorsque une promotion s'applique pendant leur remboursement.
- Comment modifier les champs d'une promotion déjà active sans affecter des achats futurs non encore définis.
- Comment définir les frontières exactes entre fin de période, début de période et jours récurrents.
- Quelle interface de récurrence sera la plus lisible pour le gérant.
- Comment afficher une promotion globale à un gérant qui ne peut pas la modifier.
- Comment calculer l'estimation des cafés gratuits si plusieurs promotions et achats normaux sont mélangés sur une même carte de fidélité.
- Quelle granularité conserver dans les modifications de promotion afin de produire un historique vérifiable.

Ces points exigent une validation humaine avant implémentation.
