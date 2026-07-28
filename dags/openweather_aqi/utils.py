import hashlib
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import requests
from supabase import Client, create_client

from openweather_aqi.constants import (
    CLEAN_CSV_FILENAME,
    CLEAN_DIR,
    DUCKDB_PATH,
    LOCAL_CLEAN_DIR,
    LOCAL_RAW_DIR,
    RAW_DIR,
    SUPABASE_BUCKET_NAME,
    SUPABASE_KEY,
    SUPABASE_URL,
)


def get_supabase_client() -> Client:
    if SUPABASE_KEY is None or SUPABASE_URL is None:
        raise ValueError("[ERROR] Invalid Supabase credentials")
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def list_supabase_raw_files(supabase: Client) -> dict[str, Any]:
    if SUPABASE_BUCKET_NAME is None:
        raise ValueError("[ERROR] Invalid Supabase Bucket Name")
    try:
        files = supabase.storage.from_(SUPABASE_BUCKET_NAME).list(
            path=f"{RAW_DIR}/", options={"limit": 1000}
        )
    except Exception:  # noqa: BLE001
        raise ValueError("[ERROR] Failed to list bucket files, aborting")

    return {
        f["name"]: {
            "eTag": f.get("metadata", {}).get("eTag", ""),
            "size": f.get("metadata", {}).get("size", 0),
        }
        for f in files
        if f.get("name", "").endswith(".csv")
    }


def list_local_raw_files() -> list[str]:
    return [f.name for f in LOCAL_RAW_DIR.glob("*.csv")]


def get_historical_aqi(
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


def get_city_day_data(
    self, day: datetime, city_info: dict[str, str | int | float]
) -> pd.DataFrame:
    start_ts: int = int(
        datetime(day.year, day.month, day.day, 0, 0, 0, tzinfo=timezone.utc).timestamp()
    )
    end_ts: int = int(
        (
            datetime(day.year, day.month, day.day, 0, 0, 0, tzinfo=timezone.utc)
            + timedelta(hours=23, minutes=30)
        ).timestamp()
    )

    city = str(city_info["city"])
    country = str(city_info["country"])
    lat = float(city_info["lat"])
    lon = float(city_info["lon"])

    df = pd.DataFrame(
        [
            parse_city_aqi_data(
                city,
                country,
                r,
            )
            for r in get_historical_aqi(
                self=self,
                lat=lat,
                lon=lon,
                start=start_ts,
                end=end_ts,
            )
        ]
    )

    df["lat"] = lat
    df["lon"] = lon
    return df


def raw_filename(date_str: str, country: str, city: str) -> str:
    return f"{date_str}_{country}_{city.replace(' ', '_')}.csv"


def save_raw_to_storage(supabase: Client, filename: str, df: pd.DataFrame) -> None:
    if not SUPABASE_BUCKET_NAME:
        raise ValueError("[ERROR] Invalid Supabase Bucket Name")

    buffer = io.BytesIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)
    try:
        supabase.storage.from_(SUPABASE_BUCKET_NAME).upload(
            path=f"{RAW_DIR}/{filename}",
            file=buffer.getvalue(),
            file_options={"content-type": "text/csv", "upsert": "true"},
        )
    except Exception:  # noqa: BLE001
        raise RuntimeError(
            f"[ERROR] Failed to upload raw {filename} to storage, aborting"
        )


def save_clean_to_storage(supabase: Client, df: pd.DataFrame) -> None:
    if not SUPABASE_BUCKET_NAME:
        raise ValueError("[ERROR] Invalid Supabase Bucket Name")

    buffer = io.BytesIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)
    try:
        supabase.storage.from_(SUPABASE_BUCKET_NAME).upload(
            path=f"{CLEAN_DIR}/{CLEAN_CSV_FILENAME}",
            file=buffer.getvalue(),
            file_options={"content-type": "text/csv", "upsert": "true"},
        )
    except Exception:  # noqa: BLE001
        raise RuntimeError("[ERROR] Failed to upload clean to storage, aborting")


def download_raw_bytes_from_storage(supabase: Client, filename: str) -> bytes | None:
    if not SUPABASE_BUCKET_NAME:
        raise ValueError("[ERROR] Invalid Supabase Bucket Name")

    try:
        raw_bytes = supabase.storage.from_(SUPABASE_BUCKET_NAME).download(
            f"{RAW_DIR}/{filename}"
        )
    except Exception:  # noqa: BLE001
        print(f"[WARN] Could not download raw file bytes for {filename}")
        return None
    return raw_bytes


def download_clean_from_storage(supabase: Client) -> pd.DataFrame | None:
    if not SUPABASE_BUCKET_NAME:
        raise ValueError("[ERROR] Invalid Supabase Bucket Name")

    try:
        file_bytes = supabase.storage.from_(SUPABASE_BUCKET_NAME).download(
            f"{CLEAN_DIR}/{CLEAN_CSV_FILENAME}"
        )
    except Exception:  # noqa: BLE001
        return None
    return pd.read_csv(io.BytesIO(file_bytes))


def save_raw_to_local_storage(filename: str, df: pd.DataFrame) -> None:
    Path.mkdir(LOCAL_RAW_DIR, parents=True, exist_ok=True)
    df.to_csv((LOCAL_RAW_DIR / filename), index=False, encoding="utf-8")


def read_raw_from_local_storage(filename: str) -> pd.DataFrame:
    if not LOCAL_RAW_DIR.exists():
        Path.mkdir(LOCAL_RAW_DIR, parents=True)
    return pd.read_csv(LOCAL_RAW_DIR / filename)


def save_clean_to_local_storage(df: pd.DataFrame) -> None:
    Path.mkdir(LOCAL_CLEAN_DIR, parents=True, exist_ok=True)
    df.to_csv((LOCAL_CLEAN_DIR / CLEAN_CSV_FILENAME), index=False, encoding="utf-8")


def read_clean_from_local_storage() -> pd.DataFrame | None:
    if not (LOCAL_CLEAN_DIR / CLEAN_CSV_FILENAME).exists():
        return None
    return pd.read_csv(LOCAL_CLEAN_DIR / CLEAN_CSV_FILENAME)


def compute_local_file_hash(filepath: Path) -> str:
    h = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def sync_raw_files_from_bucket(supabase: Client) -> list[str]:
    bucket_files = list_supabase_raw_files(supabase)
    local_files = (
        {f.name for f in LOCAL_RAW_DIR.glob("*.csv")}
        if LOCAL_RAW_DIR.exists()
        else set()
    )

    bucket_names = set(bucket_files.keys())

    for filename in bucket_names:
        local_path = LOCAL_RAW_DIR / filename
        meta = bucket_files[filename]
        bucket_size = meta["size"]
        bucket_etag = meta["eTag"].strip('"')

        if filename not in local_files:
            print(f"[INFO]   Downloading (missing locally): {filename}")
            _download_and_save(supabase, filename)
            continue

        local_size = local_path.stat().st_size
        if local_size != bucket_size:
            print(f"[INFO]   Downloading (size mismatch): {filename}")
            local_path.unlink()
            _download_and_save(supabase, filename)
            continue

        local_hash = compute_local_file_hash(local_path)
        if local_hash != bucket_etag:
            print(f"[INFO]   Downloading (hash mismatch): {filename}")
            local_path.unlink()
            _download_and_save(supabase, filename)
        else:
            print(f"[INFO]   Cached (up to date): {filename}")

    local_files_after = (
        {f.name for f in LOCAL_RAW_DIR.glob("*.csv")}
        if LOCAL_RAW_DIR.exists()
        else set()
    )
    orphans = local_files_after - bucket_names
    for orphan in orphans:
        print(f"[WARN]   Removing orphan: {orphan}")
        (LOCAL_RAW_DIR / orphan).unlink()

    return sorted(bucket_names)


def _download_and_save(supabase: Client, filename: str) -> None:
    Path.mkdir(LOCAL_RAW_DIR, parents=True, exist_ok=True)
    data = download_raw_bytes_from_storage(supabase, filename)
    if data is None:
        return
    (LOCAL_RAW_DIR / filename).write_bytes(data)


def connect_duckdb(read_only: bool) -> duckdb.DuckDBPyConnection:
    if not (Path(DUCKDB_PATH).exists() and Path(DUCKDB_PATH).is_file()) and read_only:
        raise FileNotFoundError("[ERROR] Could not find warehouse.duckdb file")
    Path.mkdir(DUCKDB_PATH.parent, exist_ok=True)
    return duckdb.connect(str(DUCKDB_PATH), read_only=read_only)
