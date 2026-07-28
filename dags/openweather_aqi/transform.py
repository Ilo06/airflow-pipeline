import numpy as np
import pandas as pd

from openweather_aqi.constants import (
    AIR_POLLUTANTS,
    AQI_RELATED_POLLUTANTS,
    CLEAN_CSV_FILENAME,
    OPENWEATHER_BOUNDS,
)
from openweather_aqi.utils import (
    get_supabase_client,
    read_raw_from_local_storage,
    save_clean_to_local_storage,
    save_clean_to_storage,
    sync_raw_files_from_bucket,
)


class AQITransformer:
    def __init__(self):
        self.supabase = get_supabase_client()

    def transform(self):
        csv_files = sync_raw_files_from_bucket(self.supabase)

        if not csv_files:
            print("[WARN] No raw files to process.")
            return

        data_frames: list[pd.DataFrame] = [
            read_raw_from_local_storage(filename) for filename in csv_files
        ]
        combined = pd.concat(data_frames, ignore_index=True)
        if combined is None or combined.empty:
            print("[WARN] No raw data to transform")
            return

        combined = _format_string(combined)
        combined = _fill_missing_coordinates(combined)
        combined = _sort_by_date(combined)
        combined = _audit_pollutant(combined)
        combined = _interpolate_pollutant_and_re_evaluate_aqi(combined)
        combined = _enrich_aqi(combined)
        combined = _order_columns(combined)

        save_clean_to_storage(self.supabase, combined)
        save_clean_to_local_storage(combined)

        print(f"[INFO] Clean data saved: {CLEAN_CSV_FILENAME} ({len(combined)} rows)")


def _fill_missing_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    # Some csv files do not have the coordinates of the city
    df["lat"] = df.groupby(by=["city", "country"])["lat"].bfill().ffill()
    df["lon"] = df.groupby(by=["city", "country"])["lon"].bfill().ffill()
    return df


def _format_string(df: pd.DataFrame) -> pd.DataFrame:
    # Convert all strings column that are empty to null
    str_columns = df.select_dtypes(include="str").columns
    for col in str_columns:
        df[col] = df[col].str.strip()
    df = df.replace("", np.nan)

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
    for col in ["aqi", *AIR_POLLUTANTS]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in [*AIR_POLLUTANTS]:
        df[col] = np.where(df[col] < 0, np.nan, df[col])

    # Set aqi out of bounds (1-5) value to null
    df["aqi"] = np.where((df["aqi"] > 5) | (df["aqi"] < 1), np.nan, df["aqi"])
    return df


def _interpolate_pollutant_and_re_evaluate_aqi(df: pd.DataFrame) -> pd.DataFrame:
    # Keep where values are nan to recalculate AQI after interpolation of pollutant value
    records_with_na = df[AQI_RELATED_POLLUTANTS].isna()

    # Interpolate values from the neighboring hour data and from same city
    for col in ["aqi", *AIR_POLLUTANTS]:
        df[col] = df.groupby(["city", "country"])[col].transform(
            lambda record: record.interpolate(
                method="linear", limit_direction="both", limit=12
            )
        )

    # Re-evaluate the AQI on modified rows
    modified_record_index = (records_with_na & df[AQI_RELATED_POLLUTANTS].notna()).any(
        axis=1
    )

    scores: pd.DataFrame = pd.DataFrame(index=df.index)
    for pollutant, limit in OPENWEATHER_BOUNDS.items():
        scores[pollutant] = pd.cut(
            df[pollutant],
            bins=limit,
            labels=[1, 2, 3, 4, 5],
            right=True,
        ).astype("Int64")
        df[f"{pollutant}_category"] = pd.cut(
            df[pollutant],
            bins=limit,
            labels=["Good", "Fair", "Moderate", "Poor", "Very Poor"],
            right=True,
        )
    highest_aqi = scores.max(axis=1)

    df.loc[modified_record_index, "aqi"] = highest_aqi[modified_record_index]
    df["aqi"] = df["aqi"].astype("Int64")
    return df


def _enrich_aqi(df: pd.DataFrame) -> pd.DataFrame:
    # Create a column for aqi label
    df["aqi_category"] = pd.cut(
        df["aqi"],
        bins=[0, 1, 2, 3, 4, 5],
        labels=["Good", "Fair", "Moderate", "Poor", "Very Poor"],
        right=True,
    )
    return df


def _order_columns(df: pd.DataFrame) -> pd.DataFrame:
    important_columns: list[str] = [
        "city",
        "country",
        "datetime",
        "lat",
        "lon",
        "aqi",
        "aqi_category",
    ]

    additional_columns: list[str] = [
        col for col in df.columns if col not in important_columns
    ]

    return df[important_columns + additional_columns]


if __name__ == "__main__":
    AQITransformer().transform()