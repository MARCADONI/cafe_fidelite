# Rétrospective — Version 4

## Ce qui a bien fonctionné

Le devoir 4 nous a permis de passer d'une application fonctionnant localement à une application déployée sur AWS. L'utilisation de Docker Compose a facilité la séparation des composants Django, Gunicorn, Nginx et PostgreSQL.

La conservation des règles métier dans les services a également été un choix pertinent. L'analyse du dépôt réalisée avant le devoir 5 montre notamment que l'attribution des étampes est centralisée, ce qui devrait faciliter l'intégration des promotions sans réécrire l'ensemble de l'application.

## Les difficultés et limites

La configuration manuelle de l'infrastructure AWS a nécessité plusieurs étapes et une attention particulière à la sécurité, aux variables d'environnement et à la persistance des données.

Notre architecture V4 repose sur une seule instance EC2. Cette instance constitue un point unique de défaillance. La base PostgreSQL est également hébergée dans un conteneur sur cette même machine.

L'analyse préparatoire du devoir 5 a révélé deux autres limites : les migrations sont exécutées au démarrage de chaque conteneur applicatif et les tests du pipeline semblent utiliser SQLite malgré la présence d'un service PostgreSQL.

Ces choix doivent être réévalués avant de passer à une architecture distribuée.

## Les améliorations pour la V5

Pour cette dernière version, nous souhaitons mieux anticiper les contraintes de disponibilité, de concurrence et de cohérence des données.

Nous allons notamment séparer la base de données des serveurs applicatifs, centraliser l'exécution des migrations et garantir que les deux instances utilisent la même version et une configuration cohérente.

Nous souhaitons également améliorer notre utilisation de l'intelligence artificielle. Plutôt que de simplement intégrer du code proposé, nous allons encadrer l'agent par des consignes spécifiques, valider les décisions avant l'implémentation et effectuer une revue systématique des modifications et des tests.