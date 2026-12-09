import json

import pytest

from app import repository, user_products

PROFILE = {"skin_type": "oily", "sensitivity": "low", "concerns": ["acne"], "experience": "intermediate"}
BODY = {"name": "My Toner", "brand": "MyOwnBrand", "category": "toner", "ingredients": ["Aqua", "Niacinamide"]}


def register(client, email="an@example.com"):
    return client.post("/auth/register", json={"email": email, "password": "matkhau123"}).json()["token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def create(client, token, **changes):
    return client.post("/me/products", json={**BODY, **changes}, headers=auth(token))


def test_create_list_update_delete(client):
    token = register(client)
    created = create(client, token)
    assert created.status_code == 201
    p = created.json()
    assert p["id"].startswith("u-") and len(p["id"]) == 34
    assert p["custom"] is True and p["verified"] is False and p["source_url"] is None
    assert "niacinamide" in p["active_classes"]

    listed = client.get("/me/products", headers=auth(token)).json()
    assert [x["id"] for x in listed] == [p["id"]]

    renamed = client.put(f"/me/products/{p['id']}", json={**BODY, "name": "Renamed"}, headers=auth(token))
    assert renamed.status_code == 200 and renamed.json()["name"] == "Renamed"
    assert renamed.json()["id"] == p["id"]

    assert client.delete(f"/me/products/{p['id']}", headers=auth(token)).status_code == 204
    assert client.get("/me/products", headers=auth(token)).json() == []


def test_products_are_private(client):
    a = register(client, "a@example.com")
    b = register(client, "b@example.com")
    pid = create(client, a).json()["id"]

    assert client.get("/me/products", headers=auth(b)).json() == []
    assert client.put(f"/me/products/{pid}", json=BODY, headers=auth(b)).status_code == 404
    assert client.delete(f"/me/products/{pid}", headers=auth(b)).status_code == 404
    assert client.get("/products", params={"q": "MyOwnBrand"}).json()["total"] == 0
    assert client.get(f"/products/{pid}").status_code == 404
    brands = {f["value"] for f in client.get("/products/facets").json()["brands"]}
    assert "MyOwnBrand" not in brands
    # Still there for its owner.
    assert len(client.get("/me/products", headers=auth(a)).json()) == 1


def test_requires_sign_in(client):
    assert client.get("/me/products").status_code == 401
    assert client.post("/me/products", json=BODY).status_code == 401
    assert client.post("/me/products/preview", json={"ingredients": ["Aqua"]}).status_code == 401
    assert client.put("/me/products/u-x", json=BODY).status_code == 401
    assert client.delete("/me/products/u-x").status_code == 401


def test_declared_actives_need_inci_evidence(client):
    token = register(client)
    actives = [{"name": "niacinamide", "percent": 10}, {"name": "retinoid", "percent": 1}]
    p = create(client, token, actives=actives).json()
    assert p["actives"] == [{"name": "niacinamide", "percent": 10.0}]
    assert "retinoid" not in p["active_classes"]


@pytest.mark.parametrize("changes", [
    {"ingredients": []},
    {"ingredients": ["  ", ""]},
    {"ingredients": [f"Ingredient {i}" for i in range(151)]},
    {"ingredients": ["Aqua", "x" * 201]},
    {"name": ""},
    {"name": "   "},
    {"brand": "b" * 121},
    {"category": "shampoo"},
    {"price_vnd": -1},
])
def test_validation(client, changes):
    token = register(client)
    assert create(client, token, **changes).status_code == 422


def test_strings_are_trimmed(client):
    token = register(client)
    p = create(client, token, name="  x  ", brand=" B ", size="  ", ingredients=[" Aqua ", "", "Glycerin"]).json()
    assert p["name"] == "x" and p["brand"] == "B" and p["size"] is None
    assert p["ingredients"] == ["Aqua", "Glycerin"]


def test_limit(client, monkeypatch):
    monkeypatch.setattr(user_products, "MAX_USER_PRODUCTS", 2)
    token = register(client)
    assert create(client, token).status_code == 201
    assert create(client, token).status_code == 201
    third = create(client, token)
    assert third.status_code == 400
    assert len(client.get("/me/products", headers=auth(token)).json()) == 2


def test_delete_removes_from_saved_routine(client):
    token = register(client)
    pid = create(client, token).json()["id"]
    routine = {"am": [pid, "cerave-foaming-cleanser"], "pm": [pid], "pm_days": {pid: [0, 2]}}
    assert client.put("/me/state", json={"profile": PROFILE, "routine": routine}, headers=auth(token)).status_code == 200

    assert client.delete(f"/me/products/{pid}", headers=auth(token)).status_code == 204
    saved = client.get("/me/state", headers=auth(token)).json()["routine"]
    assert saved["am"] == ["cerave-foaming-cleanser"]
    assert saved["pm"] == []
    assert saved["pm_days"] == {}


def test_preview_does_not_save(client):
    token = register(client)
    d = client.post("/me/products/preview", json={"ingredients": ["Water", "Salicylic Acid", "Parfum"]}, headers=auth(token))
    assert d.status_code == 200
    assert "bha" in d.json()["active_classes"] and "fragrance" in d.json()["flags"]
    empty = client.post("/me/products/preview", json={"ingredients": []}, headers=auth(token))
    assert empty.status_code == 200 and empty.json() == {"active_classes": [], "flags": []}
    assert client.get("/me/products", headers=auth(token)).json() == []


def test_seed_rejects_user_prefix(tmp_path):
    path = tmp_path / "seed.json"
    item = {"id": "u-abc", "name": "X", "brand": "Y", "category": "toner", "ingredients": ["Aqua"]}
    path.write_text(json.dumps({"products": [item]}), encoding="utf-8")
    with pytest.raises(ValueError):
        repository.load_seed(path)


def test_newest_first(client):
    token = register(client)
    for name in ("A", "B", "C", "D", "E"):
        create(client, token, name=name)
    names = [p["name"] for p in client.get("/me/products", headers=auth(token)).json()]
    assert names == ["E", "D", "C", "B", "A"]
