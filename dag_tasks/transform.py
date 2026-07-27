import pandas as pd
from utils import (
    read_raw_from_local_storage,
    get_supabase_client,
    sync_raw_files_from_bucket,
    save_clean_to_storage,
    save_clean_to_local_storage,
)


class AQITransformer:
    def __init__(self):
        self.supabase = get_supabase_client()

    def transform(self):
        csv_files = sync_raw_files_from_bucket(self.supabase)

        if not csv_files:
            print("No raw files to process.")
            return

        data_frames: list[pd.DataFrame] = [
            read_raw_from_local_storage(filename) for filename in csv_files
        ]
        combined = pd.concat(data_frames, ignore_index=True)

        combined = _format_string(combined)
        combined = _sort_by_date(combined)

        save_clean_to_storage(self.supabase, combined)
        save_clean_to_local_storage(combined)

        print(f"Clean data saved: cities_aqi.csv ({len(combined)} rows)")


def _format_string(df: pd.DataFrame) -> pd.DataFrame:
    # Convert all strings column that are empty to null
    str_columns = df.select_dtypes(include="str").columns
    for col in str_columns:
        df[col] = df[col].str.strip()
    df = df.replace("", None)

    # Format city and country string
    df["city"] = df["city"].str.title()
    df["country"] = df["country"].str.upper()
    return df


def _sort_by_date(df: pd.DataFrame) -> pd.DataFrame:
    # Sorting by date and dropping duplicates
    df["datetime"] = pd.to_datetime(
        df["datetime"], format="%Y-%m-%d-%H:%M:%S", cache=True, errors="coerce"
    )
    df = df.dropna(subset=["datetime", "city", "country"])
    df = df.sort_values(
        by=["datetime", "city", "country"], ascending=[False, True, True]
    )
    return df.drop_duplicates(subset=["datetime", "city", "country"], keep="first")
