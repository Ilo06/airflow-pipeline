import pandas as pd
import requests
from datetime import datetime, timezone
from supabase import Client
from constants import OPENWEATHER_API_KEY, CITIES
from utils import (
    get_supabase_client,
    list_supabase_raw_files,
    parse_city_aqi_data,
    raw_filename,
    save_raw_to_storage,
    save_raw_to_local_storage,
)

 
class HistoricalExtractor:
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

    def extract(self, end_datetime: datetime) -> None:
        if not end_datetime:
            raise ValueError("HistoricalExtractor need an end datetime")

        unix_now_ts = int(end_datetime.astimezone(timezone.utc).timestamp())
        unix_start_ts = unix_now_ts - (365 * 24 * 60 * 60)

        raw_csv_list = list_supabase_raw_files(self.supabase)

        for item in CITIES:
            city = str(item["city"])
            country = str(item["country"])
            lat = float(item["lat"])
            lon = float(item["lon"])

            existing = [
                f for f in raw_csv_list if city.replace(" ", "_") in f and country in f
            ]
            if existing:
                print(f"Skipping {city} {len(existing)} file(s) already exist")
                continue

            print(f"Fetching historical data for {city} ({country})...")

            df = pd.DataFrame(
                [
                    parse_city_aqi_data(city, country, r)
                    for r in self._get_historical_aqi(
                        lat, lon, unix_start_ts, unix_now_ts
                    )
                ]
            )
            df["date"] = pd.to_datetime(
                df["datetime"], format="%Y-%m-%d-%H:%M:%S", errors="coerce"
            )

            for date_val, day_df in df.groupby("date"):
                date_str = str(date_val)

                filename = raw_filename(date_str, country, city)
                save_raw_to_storage(
                    self.supabase, filename, day_df.drop(columns=["date"])
                )
                save_raw_to_local_storage(filename, day_df.drop(columns=["date"]))

                print(f"  Uploaded and Saved: {filename} ({len(day_df)} rows)")

        print("Historical extraction complete.")
