from datetime import datetime, timezone

from supabase import Client

from openweather_aqi.constants import CITIES, OPENWEATHER_API_KEY
from openweather_aqi.utils import (
    get_city_day_data,
    get_supabase_client,
    raw_filename,
    save_raw_to_local_storage,
    save_raw_to_storage,
)


class AQIExtractor:
    def __init__(self):
        self.api_key: str | None = OPENWEATHER_API_KEY
        if not self.api_key:
            raise ValueError("[ERROR] No OpenWeather API Key found")
        self.supabase: Client = get_supabase_client()

    def extract(self) -> None:
        now = datetime.now(timezone.utc)
        today_start: datetime = datetime(
            now.year, now.month, now.day, 0, 0, 0, tzinfo=timezone.utc
        )
        for item in CITIES:
            df = get_city_day_data(self, today_start, item)
            if df.empty:
                print(
                    f"[WARN] Could not extract data for {item['city']}, {item['country']}"
                )
                continue

            filename = raw_filename(
                today_start.strftime("%Y-%m-%d"),
                df["country"].iloc[0],
                df["city"].iloc[0],
            )
            save_raw_to_storage(self.supabase, filename, df)
            save_raw_to_local_storage(filename, df)

            print(f"[INFO] Uploaded and saved: {filename}")

        print("[INFO] Today latest data saved")


if __name__ == "__main__":
    AQIExtractor().extract()
