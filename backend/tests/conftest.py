import os

# Tests never call the real OpenRouter API, even when backend/.env holds a key: an existing
# variable wins over the .env file. Tests that need a key patch settings themselves.
os.environ["OPENROUTER_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import app
from app.models import Product, Profile, Routine
from app.repository import load_seed, upsert_products


def make_product(pid: str, category: str, ingredients: list[str], **extra) -> Product:
    return Product(id=pid, name=extra.pop("name", pid), brand=extra.pop("brand", "Test"),
                   category=category, ingredients=ingredients, **extra)


@pytest.fixture
def catalog() -> dict[str, Product]:
    """Small synthetic catalog covering the rules under test."""
    items = [
        make_product("cleanser", "cleanser", ["Aqua", "Glycerin", "Cocamidopropyl Betaine"], texture="gel", price_vnd=200_000),
        make_product("remover", "makeup_remover", ["Aqua", "Poloxamer 184"], texture="liquid", price_vnd=150_000),
        make_product("moisturizer", "moisturizer", ["Aqua", "Glycerin", "Ceramide NP", "Sodium Hyaluronate"], texture="lotion", price_vnd=300_000),
        make_product("sunscreen", "sunscreen", ["Water", "Ethylhexyl Triazone", "Glycerin"], texture="gel", price_vnd=350_000),
        make_product("retinol", "treatment", ["Squalane", "Retinol"], texture="oil", price_vnd=300_000,
                     actives=[{"name": "retinoid", "percent": 0.5}]),
        make_product("glycolic", "toner", ["Aqua", "Glycolic Acid"], texture="liquid", price_vnd=250_000,
                     actives=[{"name": "aha", "percent": 7}]),
        make_product("bha", "treatment", ["Water", "Salicylic Acid"], texture="liquid", price_vnd=400_000),
        make_product("vitc", "serum", ["Water", "Ascorbic Acid"], texture="liquid", price_vnd=350_000),
        make_product("niacinamide", "serum", ["Aqua", "Niacinamide", "Zinc PCA"], texture="gel", price_vnd=280_000),
        make_product("bpo", "treatment", ["Benzoyl Peroxide", "Water"], texture="cream", price_vnd=500_000),
        make_product("fragrant-cream", "moisturizer", ["Aqua", "Glycerin", "Parfum", "Lavandula Angustifolia (Lavender) Oil"],
                     texture="cream", price_vnd=300_000),
        make_product("coconut-balm", "moisturizer", ["Cocos Nucifera (Coconut) Oil", "Beeswax"], texture="balm", price_vnd=200_000),
        make_product("bha-cleanser", "cleanser", ["Water", "Salicylic Acid", "Sodium Lauryl Sulfate"], texture="foam", price_vnd=180_000),
    ]
    return {p.id: p for p in items}


@pytest.fixture
def oily_profile() -> Profile:
    return Profile(skin_type="oily", sensitivity="low", concerns=["acne"], experience="intermediate")


@pytest.fixture
def basic_routine() -> Routine:
    return Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["remover", "cleanser", "moisturizer"])


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, expire_on_commit=False)
    with TestSession() as session:
        upsert_products(session, load_seed())

    def override():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def register_and_verify(client, email: str = "an@example.com", password: str = "matkhau123", headers: dict | None = None):
    """Register a user and complete email verification using the captured 6-digit code."""
    from app import mailer

    codes: list[str] = []
    orig = mailer.send_register_verification
    mailer.send_register_verification = lambda to, code, minutes, *rest: codes.append(code)
    try:
        reg = client.post("/auth/register", json={"email": email, "password": password}, headers=headers or {})
        if reg.status_code != 201:
            return reg
        assert codes, "expected a registration verification code to be sent"
        return client.post(
            "/auth/verify-email",
            json={"email": reg.json()["email"], "code": codes[-1]},
            headers=headers or {},
        )
    finally:
        mailer.send_register_verification = orig


def request_password_code(client, headers: dict, current_password: str | None = None) -> str:
    """Request a 6-digit password change verification code and return it."""
    from app import mailer

    codes: list[str] = []
    orig = mailer.send_password_change_code
    mailer.send_password_change_code = lambda to, code, minutes, *rest: codes.append(code)
    try:
        res = client.post(
            "/auth/change-password/request-code",
            json={"current_password": current_password},
            headers=headers,
        )
        assert res.status_code == 202, res.text
        assert codes, "expected a password change verification code to be sent"
        return codes[-1]
    finally:
        mailer.send_password_change_code = orig

