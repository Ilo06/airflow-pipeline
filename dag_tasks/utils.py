from typing import Any
from constants import SUPABASE_KEY, SUPABASE_URL
from supabase import Client, create_client


def get_supabase_client() -> Client:
    if SUPABASE_KEY is None or SUPABASE_URL is None:
        raise ValueError("Invalid Supabase credentials")
    return create_client(SUPABASE_URL, SUPABASE_KEY)
