from supabase import Client
import pandas as pd
import requests
from constants import OPENWEATHER_API_KEY, CITIES
from utils import (
    parse_city_aqi_data,
    get_supabase_client,
    raw_filename,
    save_raw_to_storage,
    save_raw_to_local_storage,
)


class AQIExtractor:
    def __init__(self):
        self.api_key: str | None = OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError("No OpenWeather API Key found")
        self.supabase: Client = get_supabase_client()

    def _get_current_aqi(self, lat: float, lon: float) -> dict:
        url = (
            f"https://api.openweathermap.org/data/2.5/air_pollution"
            f"?lat={lat}&lon={lon}&appid={self.api_key}"
        )
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        return data if data else {}

    def extract(self) -> None:
        for item in CITIES:
            city = str(item["city"])
            country = str(item["country"])
            lat = float(item["lat"])
            lon = float(item["lon"])

            df = pd.DataFrame(
                [parse_city_aqi_data(city, country, self._get_current_aqi(lat, lon))]
            )
            date_str = pd.to_datetime(
                df["datetime"], format="%Y-%m-%d-%H:%M:%S", errors="coerce"
            )

            filename = raw_filename(date_str, country, city)
            save_raw_to_storage(self.supabase, filename, df)
            save_raw_to_local_storage(filename, df)

            print(f"Uploaded and saved: {filename}")

        print("Current AQI saved")
