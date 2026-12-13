def ids(client, **params):
    res = client.get("/products", params={"limit": 100, **params})
    assert res.status_code == 200, res.text
    return [p["id"] for p in res.json()["items"]], res.json()["total"]


def items(client, **params):
    return client.get("/products", params={"limit": 100, **params}).json()["items"]


def test_single_category_still_works(client):
    found, total = ids(client, category="sunscreen")
    assert total >= 5 and found


def test_several_categories_and_brands(client):
    cats = items(client, category=["serum", "toner"])
    assert cats and {p["category"] for p in cats} == {"serum", "toner"}
    brands = items(client, brand=["CeraVe", "Cocoon"])
    assert brands and {p["brand"] for p in brands} == {"CeraVe", "Cocoon"}


def test_price_range_and_sort(client):
    cheap = items(client, max_price=200000, sort="price_asc")
    prices = [p["price_vnd"] for p in cheap]
    assert prices == sorted(prices) and max(prices) <= 200000
    desc = [p["price_vnd"] for p in items(client, min_price=500000, sort="price_desc")]
    assert desc == sorted(desc, reverse=True) and min(desc) >= 500000


def test_free_from(client):
    free = items(client, exclude=["fragrance", "drying_alcohol"])
    assert free and all(not {"fragrance", "drying_alcohol"} & set(p["flags"]) for p in free)
    _, everything = ids(client)
    assert len(free) < everything


def test_actives_must_all_be_present(client):
    both = items(client, active=["niacinamide", "ceramide"])
    assert both and all({"niacinamide", "ceramide"} <= set(p["active_classes"]) for p in both)


def test_concern_and_skin_type(client):
    acne = items(client, concern="acne")
    from app.models import Concern
    from app.scoring.kb import CONCERN_ACTIVES

    wanted = {c.value for c in CONCERN_ACTIVES[Concern.acne]}
    assert acne and all(wanted & set(p["active_classes"]) for p in acne)
    dry = items(client, skin_type="dry")
    assert dry and all(not p["skin_types"] or "dry" in p["skin_types"] for p in dry)
    assert "cosrx-oil-free-ultra-moisturizing-lotion" not in [p["id"] for p in dry]  # oily/combination only


def test_filters_combine_with_search(client):
    found, total = ids(client, q="cerave", category="cleanser", skin_type="dry")
    assert found == ["cerave-hydrating-cleanser"] and total == 1


def test_pagination_total(client):
    page1, total = ids(client, limit=10)
    page2, _ = ids(client, limit=10, offset=10)
    assert total >= 30 and not set(page1) & set(page2)


def test_invalid_values_are_rejected(client):
    assert client.get("/products", params={"exclude": "gluten"}).status_code == 422
    assert client.get("/products", params={"sort": "random"}).status_code == 422


def test_facets(client):
    f = client.get("/products/facets").json()
    assert [c["value"] for c in f["categories"]][0] == "makeup_remover"
    assert sum(c["count"] for c in f["categories"]) >= 30
    assert any(b["value"] == "CeraVe" and b["count"] >= 4 for b in f["brands"])
    assert f["actives"][0]["count"] >= f["actives"][-1]["count"]
    assert f["min_price"] < f["max_price"]


def test_search_finds_products_by_the_actives_they_contain():
    from app.repository import search_text

    from .conftest import make_product

    p = make_product("x", "serum", ["Aqua", "Kojic Acid", "Niacinamide", "Glycerin", "Squalane", "Phenoxyethanol", "Lactic Acid"], name="Bright Serum")
    text = search_text(p)
    assert "kojic acid" in text and "niacinamide" in text
    assert "lactic acid" not in text and "aha" not in text.split()  # a trace is not searchable
    sulfur = make_product("s", "treatment", ["Sulfur 10%", "Zinc Oxide"], name="Spot Cream")
    assert "luu huynh" in search_text(sulfur)


def test_search_finds_products_by_their_type_in_vietnamese(client):
    # Product names are mostly English, so "kem chống nắng" used to find almost nothing.
    sunscreens = client.get("/products", params={"category": "sunscreen", "limit": 1}).json()["total"]
    assert client.get("/products", params={"q": "kem chống nắng", "limit": 1}).json()["total"] == sunscreens
    assert client.get("/products", params={"q": "kem chong nang", "limit": 1}).json()["total"] == sunscreens
    items = client.get("/products", params={"q": "sữa rửa mặt cerave"}).json()["items"]
    assert items and all(p["brand"] == "CeraVe" and p["category"] == "cleanser" for p in items)
    # "Nước hoa hồng" is the everyday name for toner; a rose micellar water may match too.
    toners = client.get("/products", params={"category": "toner", "limit": 1}).json()["total"]
    found = client.get("/products", params={"q": "nước hoa hồng", "category": "toner", "limit": 1}).json()["total"]
    assert found == toners
