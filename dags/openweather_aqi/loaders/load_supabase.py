import pandas as pd
from sqlalchemy import create_engine

from openweather_aqi.constants import SUPABASE_DB_URL
from openweather_aqi.loaders.load_duckdb import DuckDBLoader
from openweather_aqi.utils import connect_duckdb


class SupabaseDBLoader:
    def load(self):
        if not SUPABASE_DB_URL:
            raise ValueError("[ERROR] Supabase DB URL not set")

        try:
            con = connect_duckdb(read_only=True)
        except FileNotFoundError:
            print("[WARN] No warehouse.duckdb file found, loading DuckDB first")
            DuckDBLoader().load()
            con = connect_duckdb(read_only=True)

        dim_aqi_level: pd.DataFrame = con.execute(
            "SELECT * FROM dim_aqi_level"
        ).fetchdf()
        dim_city: pd.DataFrame = con.execute("SELECT * FROM dim_city").fetchdf()
        dim_time: pd.DataFrame = con.execute("SELECT * FROM dim_time").fetchdf()
        fact_measurements: pd.DataFrame = con.execute(
            "SELECT * FROM fact_measurements"
        ).fetchdf()

        con.close()

        engine = create_engine(SUPABASE_DB_URL)

        dim_aqi_level.to_sql("dim_aqi_level", engine, if_exists="replace", index=False)
        dim_city.to_sql("dim_city", engine, if_exists="replace", index=False)
        dim_time.to_sql("dim_time", engine, if_exists="replace", index=False)
        fact_measurements.to_sql(
            "fact_measurements", engine, if_exists="replace", index=False
        )

        print(
            f"[INFO] Supabase loaded: dim_aqi_level({len(dim_aqi_level)}), dim_city({len(dim_city)}), dim_time({len(dim_time)}), fact_measurements({len(fact_measurements)})"
        )


if __name__ == "__main__":
    SupabaseDBLoader().load()
