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

START_DATE_TIME = datetime(2026, 7, 1, 0, 0, 0)

HistoricalExtractor = historical_extractor.HistoricalExtractor()
AQIExtractor = aqi_extractor.AQIExtractor()
FillerExtractor = filler_extractor.FillerExtractor()
AQITransformer = transform.AQITransformer()
DDBLoader = load_duckdb.DuckDBLoader()
SBLoader = load_supabase.SupabaseDBLoader()

with DAG(
    "AQI_Pipeline",
    description="AQI pipeline: historical backfill, hourly extraction, cleaning, and loading",
    default_args={
        "depends_on_past": False,
        "retries": 1,
        "retry_delay": timedelta(minutes=10),
    },
    schedule="0 * * * *",
    start_date=START_DATE_TIME,
    catchup=False,
) as dag:
    task_extract_historical = PythonOperator(
        task_id="extract_historical",
        python_callable=HistoricalExtractor.extract,
        op_kwargs={"end_datetime": START_DATE_TIME},
    )

    task_extract_aqi = PythonOperator(
        task_id="extract_aqi",
        python_callable=AQIExtractor.extract,
    )

    task_fill_missing = PythonOperator(
        task_id="fill_missing",
        python_callable=FillerExtractor.fill_missing,
    )

    task_transform = PythonOperator(
        task_id="transform_clean",
        python_callable=AQITransformer.transform,
    )

    task_load_duckdb = PythonOperator(
        task_id="load_duckdb",
        python_callable=DDBLoader.load_duckdb,
    )

    task_load_supabase = PythonOperator(
        task_id="load_supabase",
        python_callable=SBLoader.load_supabase,
    )

    (
        task_extract_historical
        >> task_extract_aqi
        >> task_fill_missing
        >> task_transform
        >> task_load_duckdb
        >> task_load_supabase
    )
