import csv
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("validate_products", ROOT / "backend/scripts/validate_products.py")
vp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vp)


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_example_file_is_valid():
    out, errors, _, _ = vp.validate(load(ROOT / "data/templates/products_example.csv"))
    assert errors == []
    assert len(out) == 2 and out[0]["skin_types"] == ["oily", "combination"]


def test_template_has_all_columns():
    header = load(ROOT / "data/templates/products_example.csv")[0].keys()
    with open(ROOT / "data/templates/products_template.csv", encoding="utf-8-sig") as f:
        assert next(csv.reader(f)) == list(header)


def test_catches_bad_rows():
    rows = load(ROOT / "data/templates/products_example.csv")
    rows[0]["category"] = "kem"
    rows[0]["ingredients_raw"] += ", Parfum"
    rows[1]["spf"] = ""
    rows.append(dict(rows[0]))  # trùng
    _, errors, _, _ = vp.validate(rows)
    text = "\n".join(errors)
    assert "category" in text and "has_fragrance" in text and "spf" in text and "trùng" in text
