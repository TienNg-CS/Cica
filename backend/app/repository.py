"""Database access: conversion between ORM rows and Pydantic models."""

import json
import uuid
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .db import FrameRow, ProductRow
from .models import USER_PRODUCT_PREFIX, Category, Product, RoutineFrame, StoredFrame
from .scoring.kb import fold_vietnamese

SEED_PATH = Path(__file__).parent / "data" / "products.seed.json"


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
    row.search_text = fold_vietnamese(f"{product.brand} {product.name}")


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
