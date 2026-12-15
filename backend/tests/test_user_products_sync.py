"""A customer's own product (typed in or read from a label photo) looks the same everywhere:
in the add-product preview, in the builder's score and in the AI chat."""

import pytest

from tests.conftest import register_and_verify

KINDS = [
    # Exfoliants and retinyl in a sunscreen are traces, and its UV filters count (sunscreen only).
    dict(name="My Glow SPF 50 Sun Gel", brand="Tự thêm", category="sunscreen", texture="gel",
         ingredients=["Water", "Ethylhexyl Methoxycinnamate", "Zinc Oxide", "Glycerin", "Niacinamide",
                      "Glycolic Acid", "Salicylic Acid", "Retinyl Palmitate", "Phenoxyethanol"]),
    # Told by its name.
    dict(name="AHA Peeling Gel Mild", brand="Tự thêm", category="cleanser", texture="gel",
         ingredients=["Water", "Glycerin", "Cellulose", "Papain", "Phenoxyethanol"]),
    dict(name="Hydrocolloid Pimple Patch", brand="Tự thêm", category="treatment",
         ingredients=["Cellulose Gum", "Styrene Isoprene Styrene Block Copolymer", "Polyisobutylene"]),
    # Told by its texture.
    dict(name="Rosehip Face Oil", brand="Tự thêm", category="serum", texture="oil",
         ingredients=["Rosa Canina Fruit Oil", "Tocopherol"]),
]


@pytest.mark.parametrize("data", KINDS, ids=lambda d: d["name"])
def test_preview_shows_what_the_builder_and_ai_will_see(client, data):
    register_and_verify(client, email="sync@example.com")
    preview = client.post("/me/products/preview", json={
        "ingredients": data["ingredients"], "name": data["name"], "category": data["category"], "texture": data.get("texture"),
    }).json()
    saved = client.post("/me/products", json=data).json()
    assert sorted(preview["active_classes"]) == sorted(saved["active_classes"])
    assert preview["flags"] == saved["flags"]


def test_saving_keeps_declared_actives_that_depend_on_the_kind_of_product(client):
    register_and_verify(client, email="sync2@example.com")
    patch = client.post("/me/products", json=dict(
        name="Hydrocolloid Pimple Patch", brand="Tự thêm", category="treatment",
        ingredients=["Cellulose Gum", "Polyisobutylene"], actives=[{"name": "hydrocolloid", "percent": None}],
    )).json()
    assert patch["actives"] == [{"name": "hydrocolloid", "percent": None}]


def _own(client, **data):
    return client.post("/me/products", json={"brand": "Tự thêm", **data}).json()


def test_ai_lists_the_persons_own_products(client):
    register_and_verify(client, email="sync3@example.com")
    assert "chưa có sản phẩm tự thêm" in client.post("/ai/chat", json={"message": "Sản phẩm tự thêm của mình có gì?"}).json()["reply"]
    _own(client, name="Kem Mây Hồng", category="serum", ingredients=["Water", "Glycolic Acid 8%", "Glycerin"])
    body = client.post("/ai/chat", json={"message": "Sản phẩm tự thêm của mình có gì?"}).json()
    assert body["intent"] == "own_products" and "Kem Mây Hồng" in body["reply"] and "AHA" in body["reply"]


def test_ai_reads_a_named_own_product_as_its_actives(client):
    register_and_verify(client, email="sync4@example.com")
    pid = _own(client, name="Kem Mây Hồng", category="serum", ingredients=["Water", "Glycolic Acid 8%", "Glycerin"])["id"]
    pair = client.post("/ai/chat", json={"message": "Kem Mây Hồng của mình dùng chung với retinol được không?"}).json()
    assert pair["intent"] == "interaction_qa"
    assert any("AHA" in i["active_a"] + i["active_b"] and "Retinol" in i["active_a"] + i["active_b"] for i in pair["interactions"])
    review = client.post("/ai/chat", json={"message": "Kem Mây Hồng có hợp da nhạy cảm không?"}).json()
    assert review["intent"] == "product_handoff" and [p["id"] for p in review["products"]] == [pid]


def test_own_products_stay_private_in_the_chat(client):
    register_and_verify(client, email="owner@example.com")
    _own(client, name="Kem Mây Hồng", category="serum", ingredients=["Water", "Glycolic Acid 8%"])
    client.cookies.clear()
    register_and_verify(client, email="other@example.com")
    body = client.post("/ai/chat", json={"message": "Sản phẩm tự thêm của mình có gì?"}).json()
    assert "Kem Mây Hồng" not in body["reply"]
