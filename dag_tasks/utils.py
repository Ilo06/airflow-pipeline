from typing import Any
from datetime import datetime, timezone
from constants import SUPABASE_KEY, SUPABASE_URL
from supabase import Client, create_client


def get_supabase_client() -> Client:
    if SUPABASE_KEY is None or SUPABASE_URL is None:
        raise ValueError("Invalid Supabase credentials")
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def parse_city_aqi_data(city: str, country: str, record) -> dict[str, Any]:
    return {
        "city": city,
        "country": country,
        "datetime": datetime.fromtimestamp(record["dt"], tz=timezone.utc).strftime(
            "%Y-%m-%d-%H:%M:%S"
        ),
        "aqi": record["main"]["aqi"],
        "co": record["components"]["co"],
        "no": record["components"]["no"],
        "no2": record["components"]["no2"],
        "o3": record["components"]["o3"],
        "so2": record["components"]["so2"],
        "pm2_5": record["components"]["pm2_5"],
        "pm10": record["components"]["pm10"],
        "nh3": record["components"]["nh3"],
    }

def raw_filename(date_str: str, country: str, city: str) -> str:
    return f"{date_str}_{country}_{city.replace(' ', '_')}.csv"