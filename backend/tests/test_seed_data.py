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
