from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
from supabase import Client

from openweather_aqi.constants import (
    BACKFILL_DAYS_COUNT,
    BACKFILL_END_DATE,
    CITIES,
    OPENWEATHER_API_KEY,
)
from openweather_aqi.utils import (
    get_supabase_client,
    list_local_raw_files,
    list_supabase_raw_files,
    parse_city_aqi_data,
    raw_filename,
    save_raw_to_local_storage,
    save_raw_to_storage,
)


class HistoricalExtractor:
    def __init__(self):
        self.api_key: str | None = OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError("[ERROR] No OpenWeather API Key found")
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

    def extract(self) -> None:
        end_datetime: datetime = BACKFILL_END_DATE - timedelta(seconds=1)

        local_hist = [f for f in list_local_raw_files() if f.startswith("hist")]
        start_date = (
            end_datetime - timedelta(days=BACKFILL_DAYS_COUNT) + timedelta(seconds=1)
        )
        expected_months = (
            (end_datetime.year - start_date.year) * 12
            + (end_datetime.month - start_date.month)
            + 1
        )
        if len(local_hist) >= len(CITIES) * expected_months:
            print(
                f"[INFO] Historical data already exists locally ({len(local_hist)} files), skipping."
            )
            return

        unix_now_ts = int(end_datetime.astimezone(timezone.utc).timestamp())
        unix_start_ts = unix_now_ts - (BACKFILL_DAYS_COUNT * 24 * 60 * 60)

        raw_csv_list = _filter_historical_csv(
            list(list_supabase_raw_files(self.supabase).keys())
        )

        for item in CITIES:
            city = str(item["city"])
            country = str(item["country"])
            lat = float(item["lat"])
            lon = float(item["lon"])

            existing = [
                f for f in raw_csv_list if city.replace(" ", "_") in f and country in f
            ]
            if len(existing) >= expected_months:
                print(
                    f"[INFO] Skipping {city}: {len(existing)}/{expected_months} month(s) covered"
                )
                continue

            print(f"[INFO] Fetching historical data for {city} ({country})...")

            df = pd.DataFrame(
                [
                    parse_city_aqi_data(city, country, r)
                    for r in self._get_historical_aqi(
                        lat, lon, unix_start_ts, unix_now_ts
                    )
                ]
            )
            df["lat"] = lat
            df["lon"] = lon

            df["date"] = pd.to_datetime(
                df["datetime"], format="%Y-%m-%d-%H:%M:%S", errors="coerce"
            ).dt.to_period("M")

            for date_val, month_df in df.groupby("date"):
                date_str = str(date_val)

                filename = f"hist-{raw_filename(date_str, country, city)}"
                save_raw_to_storage(
                    self.supabase, filename, month_df.drop(columns=["date"])
                )
                save_raw_to_local_storage(filename, month_df.drop(columns=["date"]))

                print(f"[INFO]   Uploaded and Saved: {filename} ({len(month_df)} rows)")

        print("[INFO] Historical extraction complete.")


def _filter_historical_csv(filenames: list[str]) -> set[str]:
    return set(filter(lambda fname: fname.startswith("hist"), filenames))


if __name__ == "__main__":
    HistoricalExtractor().extract()