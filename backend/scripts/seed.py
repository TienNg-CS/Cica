"""Nạp dữ liệu mẫu vào Supabase.

Chạy từ thư mục gốc dự án:
    python backend/scripts/seed.py            # nạp thật
    python backend/scripts/seed.py --dry-run  # chỉ kiểm tra, không cần database
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

DATA = ROOT / "data"


def load(name: str) -> list[dict]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def build_name_map(ingredients: list[dict]) -> dict[str, str]:
    """tên/alias viết thường -> inci_name"""
    m = {}
    for ing in ingredients:
        m[ing["inci_name"].lower()] = ing["inci_name"]
        for a in ing.get("aliases", []):
            m[a.lower()] = ing["inci_name"]
    return m


def match_ingredients(raw: str, name_map: dict[str, str]) -> list[tuple[int, str]]:
    """Trả về [(position, inci_name)] cho các thành phần nhận diện được."""
    out, seen = [], set()
    for i, part in enumerate(raw.split(","), start=1):
        inci = name_map.get(part.strip().lower())
        if inci and inci not in seen:
            seen.add(inci)
            out.append((i, inci))
    return out


def main(dry_run: bool) -> None:
    ingredients = load("sample_ingredients.json")
    products = load("sample_products.json")
    name_map = build_name_map(ingredients)

    unmatched = set()
    links_total = 0
    for p in products:
        found = {n for _, n in match_ingredients(p["ingredients_raw"], name_map)}
        links_total += len(found)
        for part in p["ingredients_raw"].split(","):
            if part.strip().lower() not in name_map:
                unmatched.add(part.strip())
    print(f"{len(ingredients)} thành phần, {len(products)} sản phẩm, {links_total} liên kết sản phẩm-thành phần")
    if unmatched:
        print("Thành phần chưa có trong bảng ingredients:", ", ".join(sorted(unmatched)))

    if dry_run:
        print("--dry-run: không ghi vào database.")
        return

    from app.db import get_client

    db = get_client()
    db.table("ingredients").upsert(ingredients, on_conflict="inci_name").execute()
    id_by_inci = {r["inci_name"]: r["id"] for r in db.table("ingredients").select("id,inci_name").execute().data}

    saved = db.table("products").upsert(products, on_conflict="name,brand,size_ml").execute().data
    raw_by_key = {(p["name"], p["brand"], p["size_ml"]): p["ingredients_raw"] for p in products}

    links = []
    for row in saved:
        raw = raw_by_key[(row["name"], row["brand"], row["size_ml"])]
        for pos, inci in match_ingredients(raw, name_map):
            links.append({"product_id": row["id"], "ingredient_id": id_by_inci[inci], "position": pos})
    if links:
        db.table("product_ingredients").upsert(links, on_conflict="product_id,ingredient_id").execute()
    print(f"Đã nạp {len(saved)} sản phẩm và {len(links)} liên kết thành phần.")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
