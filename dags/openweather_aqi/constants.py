import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from dotenv import load_dotenv


# Add the directory to python path
# so each task can be ran independently easily
def _setup_path():
    _dir = Path(__file__).resolve().parent
    while _dir.name != "dags" and _dir != _dir.parent:
        _dir = _dir.parent
    if str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))


# Pipeline configuration
BACKFILL_END_DATE: datetime = datetime(2026, 7, 1, tzinfo=timezone.utc)
BACKFILL_DAYS_COUNT: int = 365  # How many days back to fill from backfill end date
FILLING_DAYS_COUNT: int = 2  # How many days back to fill from today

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

CLEAN_CSV_FILENAME = "all_cities.csv"

CITIES = [
    {"city": "Antananarivo", "country": "MG", "lat": -18.8792, "lon": 47.5079},
    {"city": "Paris", "country": "FR", "lat": 48.8566, "lon": 2.3522},
    {"city": "London", "country": "GB", "lat": 51.5074, "lon": -0.1278},
    {"city": "Tokyo", "country": "JP", "lat": 35.6762, "lon": 139.6503},
    {"city": "New York", "country": "US", "lat": 40.7128, "lon": -74.0060},
]

AIR_POLLUTANTS = ["co", "no2", "o3", "so2", "pm2_5", "pm10", "nh3", "no"]
AQI_RELATED_POLLUTANTS = ["co", "no2", "o3", "so2", "pm2_5", "pm10"]

RAW_FIELDS = [
    "city",
    "country",
    "datetime",
    "aqi",
    *AIR_POLLUTANTS,
    "dt",
]

# OpenWeather boundaries
OPENWEATHER_BOUNDS = {
    "so2": [-np.inf, 20, 80, 250, 350, np.inf],
    "no2": [-np.inf, 40, 70, 150, 200, np.inf],
    "pm10": [-np.inf, 20, 50, 100, 200, np.inf],
    "pm2_5": [-np.inf, 10, 25, 50, 75, np.inf],
    "o3": [-np.inf, 60, 100, 140, 180, np.inf],
    "co": [-np.inf, 4400, 9400, 12400, 15400, np.inf],
}
