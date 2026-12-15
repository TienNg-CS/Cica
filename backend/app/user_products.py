"""Products customers add themselves. Each one is private to its owner."""

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import catalog
from .db import UserProductRow, UserStateRow
from .i18n import T
from .models import USER_PRODUCT_PREFIX, ActiveSpec, Category, Detected, Product, Routine, Texture, UserProductIn
from .scoring import analyze
from .scoring.kb import fold_vietnamese

MAX_USER_PRODUCTS = 100


def new_id() -> str:
    return USER_PRODUCT_PREFIX + uuid.uuid4().hex


def as_product(product_id: str, data: UserProductIn) -> Product:
    return Product(id=product_id, verified=False, source_url=None, **data.model_dump())


def _probe(
    ingredients: list[str],
    actives: list[ActiveSpec],
    *,
    name: str = "",
    category: Category | None = None,
    texture: Texture | None = None,
) -> Product:
    # Name, category and texture are part of the analysis (UV filters only count in a sunscreen or
    # SPF product, patches and peeling gels are told by their name, an oil by its texture), so the
    # preview and the saved product must be analysed with them, exactly as the builder and AI do.
    return Product(
        id="u-preview", name=name.strip() or "-", brand="-", category=category or Category.serum,
        texture=texture, ingredients=ingredients, actives=actives,
    )


def clean_actives(
    ingredients: list[str],
    actives: list[ActiveSpec],
    *,
    name: str = "",
    category: Category | None = None,
    texture: Texture | None = None,
) -> list[ActiveSpec]:
    """Keep only declared actives the ingredient list (and name, for patches and peeling gels)
    shows, so a misread label can't invent one."""
    found = analyze(_probe(ingredients, [], name=name, category=category, texture=texture)).active_classes
    return [a for a in actives if a.name in found]


def detect(
    ingredients: list[str],
    actives: list[ActiveSpec],
    *,
    name: str = "",
    category: Category | None = None,
    texture: Texture | None = None,
) -> Detected:
    kind = dict(name=name, category=category, texture=texture)
    a = analyze(_probe(ingredients, clean_actives(ingredients, actives, **kind), **kind))
    return Detected(active_classes=sorted(a.active_classes, key=lambda c: c.value), flags=catalog.flags_of(a))


def _to_model(row: UserProductRow) -> Product:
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
        verified=False,
        source_url=None,
    )


def _apply(row: UserProductRow, data: UserProductIn) -> None:
    clean = data.model_copy(update={"actives": clean_actives(
        data.ingredients, data.actives, name=data.name, category=data.category, texture=data.texture
    )})
    for key, value in clean.model_dump(mode="json").items():
        setattr(row, key, value)
    row.search_text = fold_vietnamese(f"{data.brand} {data.name}")


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail=T("Không tìm thấy sản phẩm", "Product not found"))


def _owned(session: Session, user_id: int, product_id: str) -> UserProductRow:
    row = session.get(UserProductRow, product_id)
    if row is None or row.owner_id != user_id:
        raise _not_found()
    return row


def list_for(session: Session, user_id: int) -> list[Product]:
    rows = session.scalars(
        select(UserProductRow)
        .where(UserProductRow.owner_id == user_id)
        .order_by(UserProductRow.created_at.desc(), UserProductRow.id)
    ).all()
    return [_to_model(r) for r in rows]


def get_for(session: Session, user_id: int, ids: list[str]) -> dict[str, Product]:
    if not ids:
        return {}
    rows = session.scalars(
        select(UserProductRow).where(UserProductRow.owner_id == user_id, UserProductRow.id.in_(ids))
    ).all()
    return {r.id: _to_model(r) for r in rows}


def create(session: Session, user_id: int, data: UserProductIn) -> Product:
    count = session.scalar(select(func.count()).where(UserProductRow.owner_id == user_id)) or 0
    if count >= MAX_USER_PRODUCTS:
        raise HTTPException(
            status_code=400,
            detail=T(
                f"Bạn đã có tối đa {MAX_USER_PRODUCTS} sản phẩm tự thêm. Hãy xoá bớt trước khi thêm mới.",
                f"You already have the maximum of {MAX_USER_PRODUCTS} products. Delete some before adding more.",
            ),
        )
    # Set here (microseconds) rather than by the database, whose clock may only count seconds.
    row = UserProductRow(id=new_id(), owner_id=user_id, created_at=datetime.now(timezone.utc))
    _apply(row, data)
    session.add(row)
    session.commit()
    return _to_model(row)


def update(session: Session, user_id: int, product_id: str, data: UserProductIn) -> Product:
    row = _owned(session, user_id, product_id)
    _apply(row, data)
    session.commit()
    return _to_model(row)


def delete(session: Session, user_id: int, product_id: str) -> None:
    row = _owned(session, user_id, product_id)
    session.delete(row)
    state = session.get(UserStateRow, user_id)
    if state is not None and state.routine is not None:
        routine = Routine.model_validate(state.routine)
        state.routine = Routine(
            am=[i for i in routine.am if i != product_id],
            pm=[i for i in routine.pm if i != product_id],
            pm_days={k: v for k, v in routine.pm_days.items() if k != product_id},
        ).model_dump(mode="json")
    session.commit()
