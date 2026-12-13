"""POST /products/for-me: the builder's product search, best skin fit first, with the score."""

from app.models import Profile
from app.scoring import analyze
from app.scoring.scorer import fit_details

SENSITIVE_DRY = {"skin_type": "dry", "sensitivity": "high", "concerns": ["dehydration"], "avoid_fragrance": True}


def ranked(client, profile=SENSITIVE_DRY, **params):
    res = client.post("/products/for-me", params={"limit": 100, **params}, json={"profile": profile})
    assert res.status_code == 200, res.text
    return res.json()


def test_best_fit_comes_first_with_its_score_and_reasons(client):
    page = ranked(client, category="moisturizer")
    items = page["items"]
    assert items and page["total"] >= len(items)
    fits = [p["fit"] for p in items]
    assert fits == sorted(fits, reverse=True)
    assert all(0 <= f <= 100 for f in fits)
    assert all(p["category"] == "moisturizer" for p in items)
    top = items[0]
    assert top["fit_grade"] and len(top["fit_notes"]) <= 3
    # Biggest effects are listed first.
    deltas = [abs(n["delta"]) for n in top["fit_notes"]]
    assert deltas == sorted(deltas, reverse=True)


def test_fit_is_the_same_number_the_routine_score_uses(client):
    profile = Profile(**SENSITIVE_DRY)
    for p in ranked(client, category="serum")["items"][:5]:
        product = client.get(f"/products/{p['id']}").json()
        from app.models import Product

        expected, _ = fit_details(analyze(Product(**{k: v for k, v in product.items() if k in Product.model_fields})), profile)
        assert p["fit"] == expected


def test_fragrance_sinks_when_the_person_avoids_it(client):
    items, total = [], None
    while total is None or len(items) < total:
        page = ranked(client, offset=len(items))
        items, total = items + page["items"], page["total"]
    fragrant = [i for i, p in enumerate(items) if "fragrance" in p["flags"]]
    plain = [i for i, p in enumerate(items) if "fragrance" not in p["flags"]]
    assert fragrant and plain
    assert sum(fragrant) / len(fragrant) > sum(plain) / len(plain)
    assert any("ương liệu" in n["text"] for n in items[fragrant[0]]["fit_notes"])


def test_text_search_and_paging(client):
    found = ranked(client, q="anua")["items"]
    assert found and all("anua" in (p["brand"] + p["name"]).lower() for p in found)
    first = ranked(client, limit=5)["items"]
    second = ranked(client, limit=5, offset=5)["items"]
    assert len(first) == 5 and not {p["id"] for p in first} & {p["id"] for p in second}
    assert first[-1]["fit"] >= second[0]["fit"]


def test_english_reasons(client):
    res = client.post("/products/for-me", params={"limit": 3}, headers={"Accept-Language": "en"}, json={"profile": SENSITIVE_DRY})
    assert res.status_code == 200
    item = res.json()["items"][0]
    assert item["fit_grade"] in {"Great fit", "Good", "Needs changes", "Poor fit"}


def test_profile_is_required(client):
    assert client.post("/products/for-me", json={}).status_code == 422
