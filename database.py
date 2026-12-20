import os
from supabase import create_client, Client

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)


def init_db():
    # The 'tracked_products' table is already created in Supabase via SQL Editor.
    pass


def add_product(user_id: int, url: str, target_price: float, last_price: float):
    supabase.table("tracked_products").insert({
        "user_id": user_id,
        "url": url,
        "target_price": target_price,
        "last_price": last_price,
    }).execute()


def get_user_products(user_id: int):
    resp = (
        supabase.table("tracked_products")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    return resp.data


def get_all_products():
    resp = supabase.table("tracked_products").select("*").execute()
    return resp.data


def update_price(product_id: int, new_price: float):
    supabase.table("tracked_products").update({
        "last_price": new_price
    }).eq("id", product_id).execute()


def delete_product(product_id: int):
    supabase.table("tracked_products").delete().eq("id", product_id).execute()