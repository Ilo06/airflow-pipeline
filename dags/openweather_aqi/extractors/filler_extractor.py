from datetime import datetime, timedelta, timezone

from supabase import Client

from openweather_aqi.constants import CITIES, FILLING_DAYS_COUNT, OPENWEATHER_API_KEY
from openweather_aqi.utils import (
    get_city_day_data,
    get_supabase_client,
    list_local_raw_files,
    raw_filename,
    save_raw_to_local_storage,
    save_raw_to_storage,
    sync_raw_files_from_bucket,
)


class FillerExtractor:
    def __init__(self):
        self.api_key: str | None = OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError("[ERROR] No OpenWeather API Key found")
        self.supabase: Client = get_supabase_client()

    def extract(self):
        now = datetime.now(timezone.utc)
        today: datetime = datetime(
            now.year, now.month, now.day, 0, 0, 0, 0, tzinfo=timezone.utc
        )

        sync_raw_files_from_bucket(self.supabase)
        existing_files = list_local_raw_files()

        for item in CITIES:
            city = str(item["city"])
            country = str(item["country"])

            for delta in range(FILLING_DAYS_COUNT):
                t = today - timedelta(days=(delta + 1))
                date_str = t.replace(minute=0, second=0).strftime("%Y-%m-%d")
                fname = raw_filename(date_str, country, city)

                if fname in existing_files:
                    continue

                print(f"[INFO] {city}: missing {date_str} data, fetching...")
                df = get_city_day_data(self, t, item)
                if df is None or df.empty:
                    print(f"[WARN] No data fetched for {city}, {country} on {date_str}")
                    continue

                save_raw_to_storage(self.supabase, fname, df)
                save_raw_to_local_storage(fname, df)
                print(f"[INFO]   Filled and uploaded: {fname}")


if __name__ == "__main__":
    FillerExtractor().extract()
