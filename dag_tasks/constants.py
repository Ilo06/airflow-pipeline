import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

OPENWEATHER_API_KEY: str | None = os.environ.get("OPENWEATHER_API_KEY")

SUPABASE_URL: str | None = os.environ.get("SUPABASE_URL")
SUPABASE_KEY: str | None = os.environ.get("SUPABASE_KEY")
SUPABASE_BUCKET_NAME: str | None = os.environ.get("SUPABASE_BUCKET_NAME")
SUPABASE_DB_URL: str | None = os.environ.get("SUPABASE_DB_URL")

RAW_DIR: str = "raw"
CLEAN_DIR: str = "clean"

CURRENT_PATH = Path(__file__).resolve().parent if "__file__" in locals() else Path.cwd()
LOCAL_RAW_DIR = CURRENT_PATH / "data" / "raw"
LOCAL_CLEAN_DIR = CURRENT_PATH / "data" / "clean"
DUCKDB_PATH = CURRENT_PATH / "data" / "warehouse.duckdb"

CITIES = [
    {"city": "Antananarivo", "country": "MG", "lat": -18.8792, "lon": 47.5079},
    {"city": "Paris", "country": "FR", "lat": 48.8566, "lon": 2.3522},
    {"city": "London", "country": "GB", "lat": 51.5074, "lon": -0.1278},
    {"city": "Tokyo", "country": "JP", "lat": 35.6762, "lon": 139.6503},
    {"city": "New York", "country": "US", "lat": 40.7128, "lon": -74.0060},
]

RAW_FIELDS = [
    "city",
    "country",
    "datetime",
    "aqi",
    "co",
    "no",
    "no2",
    "o3",
    "so2",
    "pm2_5",
    "pm10",
    "nh3",
    "dt",
]
