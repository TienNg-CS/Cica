from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)


def test_products_returns_list(monkeypatch):
    fake = [{"name": "A", "category": "cleanser"}]
    monkeypatch.setattr(db, "get_products", lambda category=None: fake)
    r = client.get("/api/products")
    assert r.status_code == 200
    assert r.json() == {"count": 1, "products": fake}


def test_products_passes_category(monkeypatch):
    seen = {}

    def fake(category=None):
        seen["category"] = category
        return []

    monkeypatch.setattr(db, "get_products", fake)
    client.get("/api/products?category=serum")
    assert seen["category"] == "serum"


def test_products_503_when_db_not_configured(monkeypatch):
    def boom(category=None):
        raise db.DatabaseNotConfigured("thiếu key")

    monkeypatch.setattr(db, "get_products", boom)
    r = client.get("/api/products")
    assert r.status_code == 503
