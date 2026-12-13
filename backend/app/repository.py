"""Database access: conversion between ORM rows and Pydantic models."""

from functools import lru_cache
import json
import uuid
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .db import FrameRow, ProductRow
from .i18n import Lang, get_lang
from .models import USER_PRODUCT_PREFIX, Category, Product, RoutineFrame, StoredFrame
from .labels import ACTIVE, CATEGORY
from .scoring.analysis import analyze
from .scoring.kb import fold_vietnamese, is_spf_product, is_trace, match_active, normalize_inci, one_percent_line

SEED_PATH = Path(__file__).parent / "data" / "products.seed.json"


@lru_cache(maxsize=1)
def _product_i18n_en(path: Path = SEED_PATH) -> dict[str, tuple[str | None, str | None]]:
    """Lookup map {product_id: (name_en, size_en)} loaded from the catalog seed."""
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, tuple[str | None, str | None]] = {}
    for item in data.get("products", []):
        name_en = item.get("name_en")
        size_en = item.get("size_en")
        if name_en or size_en:
            out[item["id"]] = (name_en, size_en)
    return out


def localized_name(product: Product, lang: Lang | None = None) -> str:
    """Return the product's English name when lang=='en' and a translation exists."""
    effective = lang or get_lang()
    if effective == "en":
        entry = _product_i18n_en().get(product.id)
        if entry and entry[0]:
            return entry[0]
    return product.name


def localized_size(product: Product, lang: Lang | None = None) -> str | None:
    """Return the product's English unit/size when lang=='en' and a translation exists."""
    effective = lang or get_lang()
    if effective == "en":
        entry = _product_i18n_en().get(product.id)
        if entry and entry[1]:
            return entry[1]
    return product.size


def _to_model(row: ProductRow) -> Product:
    return Product(
        id=row.id,
        name=row.name,
        brand=row.brand,
        category=row.category,
        texture=row.texture,
        price_vnd=row.price_vnd,
        size=row.size,
        skin_types=row.skin_types or [],
        ingredients=row.ingredients or [],
        actives=row.actives or [],
        verified=row.verified,
        source_url=row.source_url,
        shopee_url=row.shopee_url,
        image_url=row.image_url,
    )


def _apply(row: ProductRow, product: Product) -> None:
    data = product.model_dump(mode="json")
    for key, value in data.items():
        setattr(row, key, value)
    row.search_text = search_text(product)


# Everyday Vietnamese names for a product type, beyond its label in CATEGORY.
CATEGORY_ALIASES: dict[Category, tuple[str, ...]] = {
    Category.cleanser: ("srm",),
    Category.toner: ("nước hoa hồng",),
    Category.sunscreen: ("kcn",),
}


def search_text(product: Product) -> str:
    """What the search box matches: brand, name, the product type and the actives the product
    really contains (their names in both languages and as written on the label), so "kojic",
    "lưu huỳnh" or "sữa rửa mặt cerave" find products that don't say it in their name. Traces
    don't count, as in scoring."""
    analysis = analyze(product)
    words = [product.brand, product.name]
    words.extend(dict.__getitem__(CATEGORY, product.category))
    words.extend(CATEGORY_ALIASES.get(product.category, ()))
    en_entry = _product_i18n_en().get(product.id)
    if en_entry and en_entry[0]:
        words.append(en_entry[0])
    for cls in analysis.active_classes:
        words.extend(dict.__getitem__(ACTIVE, cls))
    line = one_percent_line(product.ingredients)
    spf = is_spf_product(product.category.value, product.name)
    for position, raw in enumerate(product.ingredients):
        d = match_active(normalize_inci(raw))
        if d and d.cls in analysis.actives and not is_trace(d.cls, position, line, {s.name: s.percent for s in product.actives}, raw, spf):
            words.append(normalize_inci(raw))
    return fold_vietnamese(" ".join(words))


def list_products(
    session: Session, q: str | None = None, category: Category | None = None, limit: int = 30, offset: int = 0
) -> tuple[list[Product], int]:
    stmt = select(ProductRow)
    if q:
        terms = fold_vietnamese(q).split()
        stmt = stmt.where(*[ProductRow.search_text.contains(term, autoescape=True) for term in terms])
    if category:
        stmt = stmt.where(ProductRow.category == category.value)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(ProductRow.brand, ProductRow.name).limit(limit).offset(offset)).all()
    return [_to_model(r) for r in rows], total


def get_products(session: Session, ids: list[str]) -> dict[str, Product]:
    if not ids:
        return {}
    rows = session.scalars(select(ProductRow).where(ProductRow.id.in_(ids))).all()
    return {r.id: _to_model(r) for r in rows}


def upsert_products(session: Session, products: list[Product]) -> int:
    for product in products:
        row = session.get(ProductRow, product.id) or ProductRow(id=product.id)
        _apply(row, product)
        session.add(row)
    session.commit()
    return len(products)


def prune_products(session: Session, keep: set[str]) -> list[str]:
    """Delete catalog products that are no longer in the seed file; return their ids.

    Customers' own products live in another table and are never touched. Saved routines that
    still name a deleted product drop it when the builder opens (the product returns 404).
    """
    stale = [pid for pid in session.scalars(select(ProductRow.id)) if pid not in keep]
    if stale:
        session.execute(delete(ProductRow).where(ProductRow.id.in_(stale)))
        session.commit()
    return sorted(stale)


def load_seed(path: Path = SEED_PATH) -> list[Product]:
    data = json.loads(path.read_text(encoding="utf-8"))
    products = [Product.model_validate(item) for item in data["products"]]
    reserved = [p.id for p in products if p.id.startswith(USER_PRODUCT_PREFIX)]
    if reserved:
        raise ValueError(f"Seed ids must not start with {USER_PRODUCT_PREFIX!r} (reserved for customers' products): {reserved}")
    return products


def create_frame(session: Session, frame: RoutineFrame) -> str:
    frame_id = uuid.uuid4().hex
    session.add(FrameRow(id=frame_id, payload=frame.model_dump(mode="json")))
    session.commit()
    return frame_id


def get_frame(session: Session, frame_id: str) -> StoredFrame | None:
    row = session.get(FrameRow, frame_id)
    if row is None:
        return None
    return StoredFrame(id=row.id, **row.payload)
