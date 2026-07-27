from index import (
    historical_extractor,
    aqi_extractor,
    filler_extractor,
    transform,
    load_duckdb,
    load_supabase,
)
from datetime import timedelta, datetime

from airflow.sdk import DAG
from airflow.providers.standard.operators.python import PythonOperator

with DAG(
    "AQI_Pipeline",
    description="AQI pipeline: historical backfill, hourly extraction, cleaning, and loading",
    default_args={
        "depends_on_past": False,
        "retries": 1,
        "retry_delay": timedelta(hours=1),
    },
    schedule="0 * * * *",
    start_date=datetime(2026, 7, 1),
    catchup=False,
) as dag:
    task_extract_historical = PythonOperator(
        task_id="extract_historical",
        python_callable=historical_extractor.HistoricalExtractor.extract,
    )

    task_extract_aqi = PythonOperator(
        task_id="extract_aqi",
        python_callable=aqi_extractor.AQIExtractor.extract,
    )

    task_fill_missing = PythonOperator(
        task_id="fill_missing",
        python_callable=fill_missing,
    )

    task_transform = PythonOperator(
        task_id="transform_clean",
        python_callable=transform.AQITransformer.transform,
    )

    task_load_duckdb = PythonOperator(
        task_id="load_duckdb",
        python_callable=load_duckdb.DuckDBLoader.load_duckdb,
    )

    task_load_supabase = PythonOperator(
        task_id="load_supabase",
        python_callable=load_supabase.SupabaseDBLoader.load_supabase,
    )

    (
        task_extract_historical
        >> task_extract_aqi
        >> task_fill_missing
        >> task_transform
        >> task_load_duckdb
        >> task_load_supabase
    )
