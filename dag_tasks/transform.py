import pandas as pd
import numpy as np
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
        combined = _audit_pollutant(combined)
        combined = _interpolate_pollutant_and_re_evaluate_aqi(combined)
        combined = _enrich_df(combined)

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


def _audit_pollutant(df: pd.DataFrame) -> pd.DataFrame:
    # Convert all the numbers field to numerics and set negative to null
    for col in ["aqi", "co", "no", "no2", "o3", "so2", "pm2_5", "pm10", "nh3"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in ["co", "no", "no2", "o3", "so2", "pm2_5", "pm10", "nh3"]:
        df[col] = np.where(df[col] < 0, np.nan, df[col])

    # Set aqi out of bounds (1-5) value to null
    df["aqi"] = np.where((df["aqi"] > 5) | (df["aqi"] < 1), np.nan, df["aqi"])
    return df


def _interpolate_pollutant_and_re_evaluate_aqi(df: pd.DataFrame) -> pd.DataFrame:
    # Keep where values are nan to recalculate AQI after interpolation of pollutant value
    records_with_na = df[["co", "no2", "o3", "so2", "pm2_5", "pm10"]].isna()

    # Interpolate values from the neighboring hour data and from same city
    for col in ["aqi", "co", "no", "no2", "o3", "so2", "pm2_5", "pm10", "nh3"]:
        df[col] = df.groupby(["city", "country"])[col].transform(
            lambda record: record.interpolate(
                method="linear", limit_direction="both", limit=12
            )
        )

    # Re-evaluate the AQI on modified rows
    modified_record_index = (
        records_with_na & df[["co", "no2", "o3", "so2", "pm2_5", "pm10"]].notna()
    ).any(axis=1)

    # OpenWeather boundaries
    OPENWEATHER_BOUNDS = {
        "so2": [-np.inf, 20, 80, 250, 350, np.inf],
        "no2": [-np.inf, 40, 70, 150, 200, np.inf],
        "pm10": [-np.inf, 20, 50, 100, 200, np.inf],
        "pm2_5": [-np.inf, 10, 25, 50, 75, np.inf],
        "o3": [-np.inf, 60, 100, 140, 180, np.inf],
        "co": [-np.inf, 4400, 9400, 12400, 15400, np.inf],
    }

    scores: pd.DataFrame = pd.DataFrame(index=df.index)
    for pollutant, limit in OPENWEATHER_BOUNDS.items():
        scores[pollutant] = pd.cut(
            df[pollutant],
            bins=limit,
            labels=[1, 2, 3, 4, 5],
            right=True,
        ).astype("Int64")
    highest_aqi = scores.max(axis=1)

    df.loc[modified_record_index, "aqi"] = highest_aqi[modified_record_index]
    df["aqi"] = df["aqi"].astype("Int64")
    return df


def _enrich_df(df: pd.DataFrame) -> pd.DataFrame:
    # Create a column for aqi label
    df["aqi_label"] = pd.cut(
        df["aqi"],
        bins=[0, 1, 2, 3, 4, 5],
        labels=["Good", "Fair", "Moderate", "Poor", "Very Poor"],
        right=True,
    )
 