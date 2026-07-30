# Rapport de projet — AQI Pipeline

## Méthode de travail du groupe

Le groupe a travaillé en feature branches avec revue par pull request sur GitHub chaque fonctionnalité étant développée séquentiellement, mergée puis intégrée à `main` après validation. Le développement a suivi l'ordre des tâches du pipeline.

## Répartition des tâches

| Membre | Contributions principales |
| :--- | :--- |
| **STD24057 (Ilo06)** | Initialisation du client Supabase, extraction AQI depuis l'API OpenWeather, upload des fichiers bruts vers le bucket, listing des fichiers raw, rédaction de `ARCHITECTURE.md` |
| **STD24052 (Gwynbleidd344)** | Backfill historique 365 jours par ville, comblement des données manquantes (48h), migration du filler vers l'API history, calcul de hash MD5 et synchronisation du cache local avec le bucket (selon taille/hash), revue de code et merge des pull requests (historique/backfill, cache/synchronisation)  |
| **STD24153 (RRTRyan)** | Transformation et nettoyage des données (tri, audit, interpolation des polluants manquants), calcul du label de qualité par polluant, gestion des erreurs et cas limites (fichiers manquants, DataFrame vide), restructuration du projet pour l'import Airflow, correctifs successifs (coordonnées, jours manquants, orphelins de synchronisation, retrait des colonnes descriptives de la table de faits) |
| **STD24137 (Thiannight)** | Connexion et construction du warehouse DuckDB (schéma en étoile : `dim_city`, `dim_time`, `fact_measurements`), export du warehouse vers Postgres/Supabase, orchestration complète du pipeline avec Airflow (`aqi_dag.py`), documentation de l'architecture d'hébergement et de stockage |

## Difficultés rencontrées et solutions

- **VPS pas assez puissante** : la mémoire disponible était insuffisante pour exécuter le pipeline (extraction + transformation + chargement) sans erreurs de mémoire. *Solution* : ajout d'un espace swap sur le serveur pour augmenter la RAM disponible.
- **Bande passante Supabase limitée** : retélécharger l'ensemble des fichiers raw à chaque run du pipeline consommait trop de bande passante. *Solution* : mise en place d'un cache local synchronisé avec le bucket par comparaison de taille puis de hash MD5, qui ne retélécharge que les fichiers nouveaux ou modifiés.

## Choix techniques justifiés

Voir [ARCHITECTURE.md](/ARCHITECTURE.md).
