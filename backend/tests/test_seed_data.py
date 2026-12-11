from app.repository import load_seed
from app.scoring import analyze


def test_seed_products_are_valid_and_unique():
    products = load_seed()
    ids = [p.id for p in products]
    assert len(products) >= 30
    assert len(ids) == len(set(ids))


def test_every_seed_product_has_ingredients_and_price():
    for p in load_seed():
        assert p.ingredients, p.id
        assert p.price_vnd and p.price_vnd > 0, p.id


def test_every_seed_product_has_shopee_url():
    products = load_seed()
    direct = 0
    for p in products:
        assert p.shopee_url and p.shopee_url.startswith("https://shopee.vn/"), p.id
        if "-i." in p.shopee_url or "/product/" in p.shopee_url:
            direct += 1
        else:
            assert p.shopee_url.startswith("https://shopee.vn/search?keyword="), p.id
    assert direct >= 900


def test_every_seed_product_has_image_url():
    for p in load_seed():
        assert p.image_url and p.image_url.startswith("/products/") and p.image_url.endswith(".webp"), p.id


def test_declared_actives_are_detected_or_kept():
    for p in load_seed():
        found = analyze(p).active_classes
        for spec in p.actives:
            assert spec.name in found, (p.id, spec.name)


def test_reseeding_removes_products_taken_out_of_the_seed():
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from app.db import Base, ProductRow
    from app.repository import load_seed, prune_products, upsert_products

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    products = load_seed()
    with Session(engine) as session:
        upsert_products(session, products)
        # An older catalog had a product (e.g. a prescription drug) that the new file dropped.
        old = products[0].model_copy(update={"id": "old-rx-gel", "name": "Old Rx Gel"})
        upsert_products(session, [old])
        removed = prune_products(session, {p.id for p in products})
        ids = set(session.scalars(select(ProductRow.id)))
    assert removed == ["old-rx-gel"]
    assert ids == {p.id for p in products}


def test_seed_ingredients_are_clean_inci():
    for p in load_seed():
        seen: set[str] = set()
        for ing in p.ingredients:
            assert ing == ing.strip() and ing, (p.id, ing)
            assert not any(c in ing for c in ("\xad", "\u200e", "\u200b", "‣", "･", "\\", '"')), (p.id, ing)
            assert ing.count("(") == ing.count(")"), (p.id, ing)
            low = ing.lower()
            assert low not in seen, (p.id, ing)
            seen.add(low)
            assert low != "2-hexanediol", (p.id, ing)
            assert "[more]" not in low and "formulated without" not in low, (p.id, ing)



def test_oil_free_products_are_not_labelled_as_oils():
    # "Oil-free" / "Oil Control" in a name describes the result, not the texture.
    import re

    from app.repository import load_seed

    wrong = [
        p.id for p in load_seed()
        if p.texture and p.texture.value == "oil" and re.search(r"oil[- ]free|oil control|non-oily|oily skin", p.name, re.I)
    ]
    assert wrong == []


def test_seed_textures_are_consistent():
    for p in load_seed():
        name_low = f"{p.brand} {p.name}".lower()
        tex = p.texture.value if p.texture else None
        if tex == "oil":
            assert p.category.value != "sunscreen", p.id
        if "mist" in name_low or "spray" in name_low:
            assert tex in ("liquid", "lotion"), (p.id, tex)
        if tex is None:
            assert any(k in name_low for k in ("patch", "miếng dán", "trouble cure")), p.id

