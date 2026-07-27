from datetime import datetime, timedelta, timezone

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG
from openweather_aqi.extractors.aqi_extractor import AQIExtractor
from openweather_aqi.extractors.filler_extractor import FillerExtractor
from openweather_aqi.extractors.historical_extractor import HistoricalExtractor
from openweather_aqi.loaders.load_duckdb import DuckDBLoader
from openweather_aqi.loaders.load_supabase import SupabaseDBLoader
from openweather_aqi.transform import AQITransformer

START_DATE_TIME = datetime(2026, 7, 1, 0, 0, 0, tzinfo=timezone.utc)

historical_extractor = HistoricalExtractor()
aqi_extractor = AQIExtractor()
filler_extractor = FillerExtractor()
transformer = AQITransformer()
duckdb_loader = DuckDBLoader()
supabase_loader = SupabaseDBLoader()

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
        python_callable=historical_extractor.extract,
        op_kwargs={"end_datetime": START_DATE_TIME},
    )

    task_extract_aqi = PythonOperator(
        task_id="extract_aqi",
        python_callable=aqi_extractor.extract,
    )

    task_fill_missing = PythonOperator(
        task_id="fill_missing",
        python_callable=filler_extractor.fill_missing,
    )

    task_transform = PythonOperator(
        task_id="transform_clean",
        python_callable=transformer.transform,
    )

    task_load_duckdb = PythonOperator(
        task_id="load_duckdb",
        python_callable=duckdb_loader.load_duckdb,
    )

    task_load_supabase = PythonOperator(
        task_id="load_supabase",
        python_callable=supabase_loader.load_supabase,
    )

    (
        task_extract_historical
        >> task_extract_aqi
        >> task_fill_missing
        >> task_transform
        >> task_load_duckdb
        >> task_load_supabase
    )
