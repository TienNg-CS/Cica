"""Kiểm tra file dữ liệu sản phẩm (CSV) và chuyển thành JSON để nạp vào database.

    python backend/scripts/validate_products.py data/my_products.csv
    python backend/scripts/validate_products.py data/my_products.csv --out data/products.json

Lỗi (ERROR) phải sửa mới xuất được JSON. Cảnh báo (WARN) nên xem lại nhưng không chặn.
Cột nhiều giá trị (skin_types, concerns) ngăn cách bằng dấu |   Ví dụ: oily|combination
"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.catalog import build_name_map, load_json, match_ingredients  # noqa: E402

CATEGORIES = {"oil_cleanser", "cleanser", "toner", "essence", "serum", "treatment", "moisturizer", "sunscreen", "mask", "exfoliant"}
STYLES = {"western", "korean", "neutral"}
TEXTURES = {"gel", "lotion", "cream", "oil", "foam", "water", "balm"}
SKIN_TYPES = {"oily", "dry", "combination", "normal", "sensitive"}
CONCERNS = {"acne", "blackheads", "dark_spots", "dullness", "aging", "redness", "dehydration", "oiliness"}
SUNSCREEN_TYPES = {"chemical", "mineral", "hybrid"}
STRENGTHS = {"none", "mild", "moderate", "strong"}
TIMES = {"am", "pm", "both"}
REQUIRED = ["name", "brand", "category", "price_vnd", "size_ml", "style", "skin_types", "strength",
            "time_of_day", "ingredients_raw", "source", "has_fragrance", "has_drying_alcohol", "has_essential_oils"]
BOOLS = ["has_fragrance", "has_drying_alcohol", "has_essential_oils", "is_comedogenic_risk"]
STRONG_TOKENS = {"retinol", "retinal", "tretinoin", "adapalene", "benzoyl peroxide"}


def parse_bool(v: str):
    v = v.strip().lower()
    if v in ("true", "1", "yes", "có", "co", "x"):
        return True
    if v in ("false", "0", "no", "không", "khong"):
        return False
    return None


def validate(rows: list[dict]) -> tuple[list[dict], list[str], list[str], Counter]:
    ing = load_json("sample_ingredients.json")
    name_map = build_name_map(ing)
    errors, warns, out, seen = [], [], [], set()
    unmatched = Counter()

    for n, r in enumerate(rows, start=2):  # dòng 1 là tiêu đề
        def err(msg): errors.append(f"dòng {n}: {msg}")
        def warn(msg): warns.append(f"dòng {n}: {msg}")

        r = {k: (v or "").strip() for k, v in r.items() if k}
        for c in REQUIRED:
            if not r.get(c):
                err(f"thiếu cột bắt buộc '{c}'")
        if r.get("name", "").startswith("[MẪU]"):
            warn("tên bắt đầu bằng [MẪU] — đây là dữ liệu giả?")

        for col, allowed in (("category", CATEGORIES), ("style", STYLES), ("strength", STRENGTHS), ("time_of_day", TIMES)):
            if r.get(col) and r[col] not in allowed:
                err(f"'{col}' = '{r[col]}' không hợp lệ (cho phép: {', '.join(sorted(allowed))})")
        if r.get("texture") and r["texture"] not in TEXTURES:
            err(f"'texture' = '{r['texture']}' không hợp lệ (cho phép: {', '.join(sorted(TEXTURES))})")

        def multi(col, allowed):
            vals = [x.strip() for x in r.get(col, "").split("|") if x.strip()]
            for v in vals:
                if v not in allowed:
                    err(f"'{col}' có giá trị '{v}' không hợp lệ (cho phép: {', '.join(sorted(allowed))})")
            return vals
        skin_types = multi("skin_types", SKIN_TYPES)
        concerns = multi("concerns", CONCERNS)

        ints = {}
        for col in ("price_vnd", "size_ml", "spf"):
            if r.get(col):
                try:
                    ints[col] = int(r[col].replace(".", "").replace(",", ""))
                except ValueError:
                    err(f"'{col}' phải là số nguyên (đang là '{r[col]}')")
        if "price_vnd" in ints and not (1000 <= ints["price_vnd"] <= 20_000_000):
            warn(f"giá {ints['price_vnd']:,}đ có vẻ bất thường (nhập đúng VNĐ, không dùng nghìn đồng?)")

        bools = {}
        for col in BOOLS:
            if r.get(col):
                b = parse_bool(r[col])
                if b is None:
                    err(f"'{col}' phải là TRUE hoặc FALSE (đang là '{r[col]}')")
                bools[col] = b

        raw = r.get("ingredients_raw", "")
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if raw and len(parts) < 4:
            warn("bảng thành phần rất ngắn, có chép đủ không?")
        low = raw.lower()
        if ("parfum" in low or "fragrance" in low) and bools.get("has_fragrance") is False:
            err("thành phần có Parfum/Fragrance nhưng has_fragrance = FALSE")
        if "alcohol denat" in low and bools.get("has_drying_alcohol") is False:
            err("thành phần có Alcohol Denat. nhưng has_drying_alcohol = FALSE")
        if any(t in low for t in STRONG_TOKENS) and r.get("strength") not in ("strong", ""):
            warn(f"có hoạt chất mạnh (retinoid/benzoyl peroxide) nhưng strength = '{r.get('strength')}'")

        if r.get("category") == "sunscreen":
            for col in ("spf", "pa", "sunscreen_type"):
                if not r.get(col):
                    err(f"kem chống nắng thiếu '{col}'")
            if r.get("sunscreen_type") and r["sunscreen_type"] not in SUNSCREEN_TYPES:
                err(f"'sunscreen_type' không hợp lệ (cho phép: {', '.join(sorted(SUNSCREEN_TYPES))})")
            if r.get("time_of_day") and r["time_of_day"] != "am":
                warn("kem chống nắng nên có time_of_day = am")
            if r.get("pa") and not r["pa"].startswith("PA+"):
                err(f"'pa' phải dạng PA+, PA++, PA+++ hoặc PA++++ (đang là '{r['pa']}')")

        key = (r.get("name", "").lower(), r.get("brand", "").lower(), ints.get("size_ml"))
        if key in seen:
            err("trùng sản phẩm (cùng tên + thương hiệu + dung tích)")
        seen.add(key)

        for p in parts:
            if p.lower() not in name_map:
                unmatched[p] += 1

        out.append({
            "name": r.get("name"), "brand": r.get("brand"), "category": r.get("category"),
            "price_vnd": ints.get("price_vnd"), "size_ml": ints.get("size_ml"),
            "style": r.get("style") or "neutral", "origin_country": r.get("origin_country") or None,
            "texture": r.get("texture") or None, "skin_types": skin_types, "concerns": concerns,
            "has_fragrance": bools.get("has_fragrance", False), "has_drying_alcohol": bools.get("has_drying_alcohol", False),
            "has_essential_oils": bools.get("has_essential_oils", False),
            "is_comedogenic_risk": bools.get("is_comedogenic_risk"),
            "spf": ints.get("spf"), "pa": r.get("pa") or None, "sunscreen_type": r.get("sunscreen_type") or None,
            "strength": r.get("strength"), "time_of_day": r.get("time_of_day"),
            "ingredients_raw": raw, "image_url": r.get("image_url") or None, "buy_url": r.get("buy_url") or None,
            "source": r.get("source"), "verified": False,
        })
    return out, errors, warns, unmatched


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--out", help="xuất JSON (chỉ khi không có lỗi)")
    args = ap.parse_args()

    with open(args.csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("File không có dòng dữ liệu nào.")
        return 1

    out, errors, warns, unmatched = validate(rows)
    for e in errors:
        print("ERROR", e)
    for w in warns:
        print("WARN ", w)
    print(f"\n{len(rows)} dòng: {len(errors)} lỗi, {len(warns)} cảnh báo.")
    if unmatched:
        top = ", ".join(f"{k} ({v})" for k, v in unmatched.most_common(15))
        print(f"Thành phần chưa có trong danh sách ingredients ({len(unmatched)}), phổ biến nhất: {top}")
        print("(Thành phần trơ không sao. Nếu là hoạt chất thì báo để thêm vào data/sample_ingredients.json.)")
    if errors:
        return 1
    if args.out:
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Đã ghi {len(out)} sản phẩm vào {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
