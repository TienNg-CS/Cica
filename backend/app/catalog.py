"""Nguồn dữ liệu sản phẩm cho engine: database (Supabase) hoặc dữ liệu mẫu trong data/."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


def load_json(name: str) -> list[dict]:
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


def load_sample_catalog() -> list[dict]:
    ingredients = load_json("sample_ingredients.json")
    group_by_inci = {i["inci_name"]: i["group"] for i in ingredients}
    name_map = build_name_map(ingredients)
    products = []
    for p in load_json("sample_products.json"):
        p = dict(p)
        p["id"] = f'sample:{p["brand"]}:{p["name"]}:{p["size_ml"]}'
        p["ingredient_list"] = [
            {"inci_name": inci, "group": group_by_inci[inci]}
            for _, inci in match_ingredients(p["ingredients_raw"], name_map)
        ]
        products.append(p)
    return products


def get_catalog() -> tuple[list[dict], str]:
    """Trả về (sản phẩm, nguồn). Dùng database nếu đã cấu hình và có dữ liệu, không thì dùng dữ liệu mẫu."""
    from app import db

    try:
        rows = db.get_catalog()
        if rows:
            return rows, "database"
    except db.DatabaseNotConfigured:
        pass
    return load_sample_catalog(), "sample"
