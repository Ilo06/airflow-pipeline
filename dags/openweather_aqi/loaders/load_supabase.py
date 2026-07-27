from sqlalchemy import create_engine
from openweather_aqi.utils import connect_duckdb
from openweather_aqi.constants import SUPABASE_DB_URL


class SupabaseDBLoader:
    def load_supabase(self):
        if not SUPABASE_DB_URL:
            raise ValueError("Supabase DB URL not set")

        con = connect_duckdb(read_only=True)

        dim_city = con.execute("SELECT * FROM dim_city").fetchdf()
        dim_time = con.execute("SELECT * FROM dim_time").fetchdf()
        fact_measurements = con.execute("SELECT * FROM fact_measurements").fetchdf()

        con.close()

        engine = create_engine(SUPABASE_DB_URL)

        dim_city.to_sql("dim_city", engine, if_exists="replace", index=False)
        dim_time.to_sql("dim_time", engine, if_exists="replace", index=False)
        fact_measurements.to_sql(
            "fact_measurements", engine, if_exists="replace", index=False
        )

        print(
            f"Supabase loaded: dim_city({len(dim_city)}), dim_time({len(dim_time)}), fact_measurements({len(fact_measurements)})"
        )
