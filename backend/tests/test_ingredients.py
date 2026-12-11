from app.ingredients import ENTRIES, ROLE_LABELS, explain_one


def detail(client, product_id):
    res = client.get(f"/products/{product_id}/ingredients")
    assert res.status_code == 200, res.text
    return res.json()


def test_every_ingredient_is_explained_in_label_order(client):
    d = detail(client, "cerave-foaming-cleanser")
    assert [i["name"] for i in d["ingredient_details"]] == d["ingredients"]
    assert [i["position"] for i in d["ingredient_details"]] == list(range(1, len(d["ingredients"]) + 1))
    assert all(i["description"] and i["role_label"] == d["roles"][i["role"]] for i in d["ingredient_details"])
    # Still carries the normal product fields.
    assert d["id"] == "cerave-foaming-cleanser" and "active_classes" in d


def test_actives_and_flags_match_the_scorer(client):
    for p in client.get("/products", params={"limit": 100}).json()["items"]:
        d = detail(client, p["id"])
        found = {i["active"] for i in d["ingredient_details"] if i["active"]}
        assert found <= set(p["active_classes"])
        flags = {f for i in d["ingredient_details"] for f in i["flags"]} - {"fragrance_allergen"}
        assert flags == set(p["flags"]), p["id"]


def test_sunscreen_filters_are_recognised(client):
    d = detail(client, "lrp-anthelios-uvmune-400-invisible-fluid")
    assert any(i["role"] == "uv_filter" for i in d["ingredient_details"])


def test_unknown_product(client):
    assert client.get("/products/nope/ingredients").status_code == 404


def test_single_ingredients():
    assert explain_one("Retinol", 3, {}).role == "active"
    assert explain_one("Retinol", 3, {}).irritation == 3
    assert explain_one("Sodium Hyaluronate", 2, {}).role == "humectant"
    assert explain_one("Cetearyl Alcohol", 1, {}).flags == []
    assert explain_one("Alcohol Denat.", 1, {}).flags == ["drying_alcohol"]
    assert explain_one("Alcohol Denat.", 20, {}).flags == []
    assert explain_one("Linalool", 20, {}).flags == ["fragrance_allergen"]
    assert explain_one("Parfum", 20, {}).role == "fragrance"
    assert explain_one("Lavandula Angustifolia Oil", 5, {}).flags == ["essential_oil"]
    assert explain_one("Totally Made Up Thing", 5, {}).role == "other"


def test_entries_use_known_roles():
    assert all(e.role in ROLE_LABELS for e in ENTRIES)


def test_modern_catalog_ingredients_are_explained():
    cases = [
        ("Ectoin", "barrier"),
        ("Hydrogenated Lecithin", "barrier"),
        ("Beta-Glucan", "soothing"),
        ("Phenylethyl Resorcinol", "active"),
        ("2-Mercaptonicotinoyl Glycine", "active"),
        ("Sodium DNA", "soothing"),
        ("Hydroxyacetophenone", "preservative"),
        ("Terephthalylidene Dicamphor Sulfonic Acid", "uv_filter"),
        ("Dipotassium Glycyrrhizinate", "soothing"),
        ("Iron Oxides (CI 77492)", "other"),
        ("Hydroxypropyl Tetrahydropyrantriol", "active"),
        ("Cetyl-PG Hydroxyethyl Palmitamide", "barrier"),
        ("Colloidal Oatmeal 0.5%", "soothing"),
        ("Magnesium PCA", "humectant"),
        ("Distilled Water", "solvent"),
    ]
    for name, expected_role in cases:
        info = explain_one(name, 3, {})
        assert info.role == expected_role, (name, info)
        assert info.description != "Chưa có mô tả cho thành phần này.", name

