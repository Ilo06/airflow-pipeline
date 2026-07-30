# AQI Pipeline — README (Stockage & Warehouse)

Pipeline Airflow de collecte horaire de la qualité de l'air (OpenWeather Air Pollution API), avec backfill historique, stockage raw/clean sur Supabase, et data warehouse en modélisation dimensionnelle (DuckDB + Postgres/Supabase).

## Villes couvertes

| Ville | Pays | Latitude | Longitude |
| :--- | :--- | ---: | ---: |
| Antananarivo | MG | -18.8792 | 47.5079 |
| Paris | FR | 48.8566 | 2.3522 |
| London | GB | 51.5074 | -0.1278 |
| Tokyo | JP | 35.6762 | 139.6503 |
| New York | US | 40.7128 | -74.0060 |

## Zones de stockage (bucket Supabase)

- `raw/` — fichiers bruts, jamais modifiés
  - Backfill historique : `hist-{AAAA-MM}_{PAYS}_{Ville}.csv` (un fichier par ville et par mois)
  - Collecte horaire / comblement : `{AAAA-MM-JJ}_{PAYS}_{Ville}.csv` (un fichier par ville et par jour)
- `clean/all_cities.csv` — fichier unique, reconstruit à chaque run à partir de `raw/`, trié par date décroissante puis ville/pays, dédupliqué sur `(datetime, city, country)`

## Contrat de données — `clean/all_cities.csv`

Une ligne par ville et par heure.

| Colonne | Type | Unité | Description |
| :--- | :--- | :--- | :--- |
| `city` | string | — | Nom de la ville (Title Case) |
| `country` | string | — | Code pays ISO (majuscules) |
| `datetime` | datetime (UTC) | — | Horodatage de la mesure, `%Y-%m-%d-%H:%M:%S` à la source |
| `lat` | float | degrés | Latitude |
| `lon` | float | degrés | Longitude |
| `aqi` | Int64 (1–5) | index | Indice de qualité de l'air OpenWeather : 1=Good, 2=Fair, 3=Moderate, 4=Poor, 5=Very Poor |
| `co` | float | µg/m³ | Monoxyde de carbone |
| `no` | float | µg/m³ | Monoxyde d'azote |
| `no2` | float | µg/m³ | Dioxyde d'azote |
| `o3` | float | µg/m³ | Ozone |
| `so2` | float | µg/m³ | Dioxyde de soufre |
| `pm2_5` | float | µg/m³ | Particules fines ≤2.5µm |
| `pm10` | float | µg/m³ | Particules ≤10µm |
| `nh3` | float | µg/m³ | Ammoniac |
| `co_impact`, `no2_impact`, `o3_impact`, `so2_impact`, `pm2_5_impact`, `pm10_impact` | Int64 (1–5) | index | Sous-score AQI de chaque polluant, calculé selon les seuils officiels OpenWeather (utilisé pour ré-évaluer `aqi` après interpolation) |

Valeurs négatives sur les polluants et `aqi` hors de la plage 1–5 sont mises à `null` avant interpolation. Les trous ≤12h sont comblés par interpolation linéaire (même ville/pays) ; `aqi` est recalculé uniquement sur les lignes modifiées, à partir du pire sous-score parmi `co, no2, o3, so2, pm2_5, pm10` (règle OpenWeather : `nh3` et `no` n'entrent pas dans le calcul de l'AQI).

## Warehouse — modélisation en étoile

- **`fact_measurements`** (table de faits)
  `city_id`, `time_id`, `aqi`, `co`, `no`, `no2`, `o3`, `so2`, `pm2_5`, `pm10`, `nh3`, `co_impact`, `no2_impact`, `o3_impact`, `so2_impact`, `pm2_5_impact`, `pm10_impact`

- **`dim_city`**
  `city_id`, `city`, `country`, `lat`, `lon`

- **`dim_time`**
  `time_id`, `datetime`, `hour`, `day`, `month`, `year`, `day_of_week`, `is_weekend`

- **`dim_aqi_level`**
  `aqi_level` (1–5), `label` (Good / Fair / Moderate / Poor / Very Poor)

Le schéma en étoile a été retenu plutôt qu'un flocon car les dimensions `city` et `time` sont peu nombreuses.

## Période couverte

- **Backfill historique** : 365 jours avant le 2026-07-01 00:00 UTC (script rejouable, un run par ville/mois, ignoré s'il est déjà présent en local)
- **Collecte horaire** : toutes les heures, à partir du 2026-07-01
- **Comblement des trous** : à chaque run, recherche des derniers jours manquant (2 jours par défaut) par ville et les récupère

Cohérence attendue : `len(fact_measurements) ≈ nb_villes × nb_heures_couvertes`. Écarts possibles : erreurs API ponctuelles, trous > 12h non interpolés, ou premiers jours du backfill non encore exécutés.

## Connexion à la base

- **Entrepôt local (dev)** : DuckDB, fichier `data/warehouse.duckdb`
- **Entrepôt cible (production)** : Postgres Supabase, via la variable d'environnement `SUPABASE_DB_URL` (`postgresql://postgres:<password>@db.<project>.supabase.co:5432/postgres`)
- **Stockage objet (raw/clean)** : bucket Supabase Storage, configuré via `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_BUCKET_NAME`
- **Clé API** : `OPENWEATHER_API_KEY`

Toutes les variables sont définies dans `dags/openweather_api/.env` (voir `dags/openweather_api/.env.example`).

## Orchestration

Pipeline Airflow (`dags/aqi_dag.py`), planifié pour s'éxécuter toutes les heures :

```
extract_historical → extract_aqi → fill_missing → transform_clean → load_duckdb → load_supabase
```
