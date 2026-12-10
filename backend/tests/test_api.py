PROFILE = {"skin_type": "oily", "sensitivity": "low", "concerns": ["acne"], "experience": "intermediate"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_meta_has_labels_and_disclaimer(client):
    meta = client.get("/meta").json()
    assert {"value": "oily", "label": "Da dầu"} in meta["skin_types"]
    assert "bác sĩ da liễu" in meta["disclaimer"]


def test_list_products_and_filter(client):
    page = client.get("/products", params={"limit": 100}).json()
    assert page["total"] >= 30
    sunscreens = client.get("/products", params={"category": "sunscreen"}).json()
    assert sunscreens["items"] and all(p["category"] == "sunscreen" for p in sunscreens["items"])


def test_search_ignores_vietnamese_accents(client):
    with_accents = client.get("/products", params={"q": "bí đao"}).json()
    without = client.get("/products", params={"q": "bi dao"}).json()
    assert with_accents["total"] >= 2
    assert with_accents["total"] == without["total"]


def test_search_by_brand_and_name(client):
    items = client.get("/products", params={"q": "cerave foaming"}).json()["items"]
    assert [p["id"] for p in items] == ["cerave-foaming-cleanser"]


def test_get_product_includes_analysis(client):
    p = client.get("/products/cerave-foaming-cleanser").json()
    assert p["brand"] == "CeraVe"
    assert {"niacinamide", "ceramide", "hyaluronic_acid"} <= set(p["active_classes"])
    assert p["shopee_url"] and p["shopee_url"].startswith("https://shopee.vn/") and "-i." in p["shopee_url"]
    assert p["image_url"] == "/products/cerave-foaming-cleanser.webp"
    sunscreen = client.get("/products/lrp-anthelios-uvmune-400-invisible-fluid").json()
    assert {"fragrance", "drying_alcohol"} <= set(sunscreen["flags"])
    assert client.get("/products/nope").status_code == 404


def test_score_endpoint(client):
    body = {
        "profile": PROFILE,
        "routine": {
            "am": ["cerave-foaming-cleanser", "the-ordinary-niacinamide-10-zinc-1", "skin1004-hyalu-cica-water-fit-sun-serum"],
            "pm": ["bioderma-sensibio-h2o", "cerave-foaming-cleanser", "paulas-choice-2-bha-liquid-exfoliant",
                   "cerave-pm-facial-moisturizing-lotion"],
        },
    }
    result = client.post("/score", json=body).json()
    assert 0 <= result["total"] <= 100
    assert {c["key"] for c in result["criteria"]} == {
        "skin_fit", "irritation", "conflicts", "completeness", "concerns", "structure", "budget",
    }
    assert len(result["products"]) == 6


def test_score_rejects_unknown_products(client):
    response = client.post("/score", json={"profile": PROFILE, "routine": {"am": ["nope"], "pm": []}})
    assert response.status_code == 422
    assert response.json()["detail"]["unknown_ids"] == ["nope"]


def test_score_rejects_invalid_profile(client):
    response = client.post("/score", json={"profile": {"skin_type": "alien"}, "routine": {}})
    assert response.status_code == 422


def test_frame_roundtrip(client):
    frame = {
        "profile": PROFILE,
        "am": [{"category": "cleanser"}, {"category": "serum", "suggested_actives": ["niacinamide"]},
               {"category": "sunscreen"}],
        "pm": [{"category": "cleanser"}, {"category": "treatment", "suggested_actives": ["bha"], "note": "2-3 tối/tuần"},
               {"category": "moisturizer"}],
        "notes": "Khung từ RAG",
    }
    created = client.post("/frames", json=frame)
    assert created.status_code == 201
    frame_id = created.json()["id"]
    assert created.json()["builder_path"] == f"/builder?frame={frame_id}"

    stored = client.get(f"/frames/{frame_id}").json()
    assert stored["id"] == frame_id
    assert stored["pm"][1]["suggested_actives"] == ["bha"]
    assert client.get("/frames/unknown").status_code == 404


def test_frame_rejects_unknown_active(client):
    frame = {"profile": PROFILE, "am": [{"category": "serum", "suggested_actives": ["unicorn"]}]}
    assert client.post("/frames", json=frame).status_code == 422
