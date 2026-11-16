"""Kết nối Supabase. Đọc SUPABASE_URL và SUPABASE_SERVICE_KEY từ file .env."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_ROOT / ".env")
load_dotenv(_ROOT / "backend" / ".env")


class DatabaseNotConfigured(RuntimeError):
    pass


@lru_cache
def get_client():
    from supabase import create_client

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise DatabaseNotConfigured(
            "Thiếu SUPABASE_URL hoặc SUPABASE_SERVICE_KEY. Hãy điền vào file .env (xem .env.example)."
        )
    return create_client(url, key)


def get_products(category: str | None = None) -> list[dict]:
    query = get_client().table("products").select("*")
    if category:
        query = query.eq("category", category)
    return query.order("price_vnd").execute().data


def get_catalog() -> list[dict]:
    """Toàn bộ sản phẩm kèm danh sách thành phần (dùng cho engine)."""
    rows = (
        get_client()
        .table("products")
        .select("*, product_ingredients(position, ingredients(inci_name, group))")
        .execute()
        .data
    )
    for r in rows:
        links = sorted(r.pop("product_ingredients", []) or [], key=lambda x: x["position"])
        r["ingredient_list"] = [
            {"inci_name": l["ingredients"]["inci_name"], "group": l["ingredients"]["group"]}
            for l in links
            if l.get("ingredients")
        ]
    return rows
