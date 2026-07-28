import pandas as pd

from openweather_aqi.constants import (
    AIR_POLLUTANTS,
    AQI_RELATED_POLLUTANTS,
    DUCKDB_PATH,
)
from openweather_aqi.utils import (
    connect_duckdb,
    download_clean_from_storage,
    get_supabase_client,
    read_clean_from_local_storage,
)


class DuckDBLoader:
    def __init__(self):
        self.supabase = get_supabase_client()
        self.path = DUCKDB_PATH

    def load(self):
        local_clean = read_clean_from_local_storage()
        df = (
            local_clean
            if local_clean is not None
            else download_clean_from_storage(self.supabase)
        )
        if df is None or df.empty:
            raise ValueError("[ERROR] No clean data available. Run transform first.")

        df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")

        con = connect_duckdb(read_only=False)

        dim_city: pd.DataFrame = (
            df[["city", "country", "lon", "lat"]]
            .drop_duplicates()
            .reset_index(drop=True)
        )
        dim_city.insert(0, "city_id", range(1, len(dim_city) + 1))

        dim_time: pd.DataFrame = (
            df[["datetime"]]
            .drop_duplicates()
            .dropna()
            .sort_values("datetime")
            .reset_index(drop=True)
        )
        dim_time.insert(0, "time_id", range(1, len(dim_time) + 1))
        dim_time["hour"] = dim_time["datetime"].dt.hour
        dim_time["day"] = dim_time["datetime"].dt.day
        dim_time["month"] = dim_time["datetime"].dt.month
        dim_time["year"] = dim_time["datetime"].dt.year
        dim_time["day_of_week"] = dim_time["datetime"].dt.day_name()
        dim_time["is_weekend"] = dim_time["day_of_week"].isin(["Saturday", "Sunday"])

        dim_aqi_level: pd.DataFrame = pd.DataFrame([
            {"aqi_level": 1, "label": "Good"},
            {"aqi_level": 2, "label": "Fair"},
            {"aqi_level": 3, "label": "Moderate"},
            {"aqi_level": 4, "label": "Poor"},
            {"aqi_level": 5, "label": "Very Poor"},
        ])

        df = df.merge(dim_city, on=["city", "country", "lon", "lat"], how="left")
        df = df.merge(dim_time, on="datetime", how="left")

        fact_measurements: pd.DataFrame = df[
            [
                "city_id",
                "time_id",
                "aqi",
                *AIR_POLLUTANTS,
                *(f"{pol}_impact" for pol in AQI_RELATED_POLLUTANTS),
            ]
        ].copy()

        con.execute("DROP TABLE IF EXISTS dim_aqi_level")
        con.execute("DROP TABLE IF EXISTS dim_city")
        con.execute("DROP TABLE IF EXISTS dim_time")
        con.execute("DROP TABLE IF EXISTS fact_measurements")

        con.execute("CREATE TABLE dim_aqi_level AS SELECT * FROM dim_aqi_level")
        con.execute("CREATE TABLE dim_city AS SELECT * FROM dim_city")
        con.execute("CREATE TABLE dim_time AS SELECT * FROM dim_time")
        con.execute("CREATE TABLE fact_measurements AS SELECT * FROM fact_measurements")

        con.close()
        print(
            f"[INFO] DuckDB loaded: dim_aqi_level({len(dim_aqi_level)}), dim_city({len(dim_city)}), dim_time({len(dim_time)}), fact_measurements({len(fact_measurements)})"
        )

if __name__ == "__main__":
    DuckDBLoader().load()