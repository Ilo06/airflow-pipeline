import pandas as pd
from utils import (
    read_raw_from_local_storage,
    get_supabase_client,
    sync_raw_files_from_bucket,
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

        print(f"Combined {len(combined)} raw rows.")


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
