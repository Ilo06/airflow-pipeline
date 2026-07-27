from supabase import Client
from datetime import datetime, timezone, timedelta
from constants import OPENWEATHER_API_KEY, CITIES
from utils import (
    get_supabase_client,
    list_supabase_raw_files,
    raw_filename,
)

class FillerExtractor:
    def __init__(self):
        self.api_key: str | None = OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError("No OpenWeather API Key found")
        self.supabase: Client = get_supabase_client()

    def fill_missing(self):
        now = datetime.now(timezone.utc)

        existing_files = list_supabase_raw_files(self.supabase)

        for item in CITIES:
            city = str(item["city"])
            country = str(item["country"])

            expected_hours = set()
            for h in range(48):
                t = now - timedelta(hours=h)
                date_str = t.strftime("%Y-%m-%d")
                hour_str = t.strftime("%H")
                fname = raw_filename(date_str, country, city)
                expected_hours.add((date_str, hour_str, fname))

            missing = [
                (d, h, f) for d, h, f in expected_hours if f not in existing_files
            ]

            if not missing:
                print(f"{city}: no missing hours")
                continue

            print(f"{city}: {len(missing)} missing hour(s), fetching...")
