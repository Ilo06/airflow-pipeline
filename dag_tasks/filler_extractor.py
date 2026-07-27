from supabase import Client
import pandas as pd
import requests
from datetime import datetime, timezone, timedelta
from constants import OPENWEATHER_API_KEY, CITIES
from utils import (
    parse_city_aqi_data,
    get_supabase_client,
    list_supabase_raw_files,
    raw_filename,
    save_raw_to_storage,
    save_raw_to_local_storage,
)

class FillerExtractor:
    def __init__(self):
        self.api_key: str | None = OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError("No OpenWeather API Key found")
        self.supabase: Client = get_supabase_client()

    def _get_historical_aqi(
        self, lat: float, lon: float, start: int, end: int
    ) -> list[dict]:
        url = (
            f"https://api.openweathermap.org/data/2.5/air_pollution/history"
            f"?lat={lat}&lon={lon}&start={start}&end={end}&appid={self.api_key}"
        )
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        return data.get("list", [])

    def fill_missing(self):
        now = datetime.now(timezone.utc)
        now_ts = int(now.timestamp())
        start_ts = now_ts - (48 * 60 * 60)

        existing_files = list_supabase_raw_files(self.supabase)

        for item in CITIES:
            city = str(item["city"])
            country = str(item["country"])
            lat = float(item["lat"])
            lon = float(item["lon"])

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
            records = self._get_historical_aqi(lat, lon, start_ts, now_ts)

            api_data = {}
            for r in records:
                dt_obj = datetime.fromtimestamp(r["dt"], tz=timezone.utc)
                key = (dt_obj.strftime("%Y-%m-%d"), dt_obj.strftime("%H"))
                api_data[key] = parse_city_aqi_data(city, country, r)

            by_date = {}
            for date_str, hour_str, fname in missing:
                key = (date_str, hour_str)
                if key in api_data:
                    by_date.setdefault(date_str, []).append(api_data[key])

            for date_str, rows in by_date.items():
                df = pd.DataFrame(rows)
                filename = raw_filename(date_str, country, city)
                save_raw_to_storage(self.supabase, filename, df)
                save_raw_to_local_storage(filename, df)
                print(f"  Filled: {filename} ({len(df)} rows)")
