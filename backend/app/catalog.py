"""Product catalog search with filters, and the option lists (facets) for the filter panel.

Text, category, brand and price are filtered in SQL. Actives, concerns, skin type and
"free from" are derived from the ingredient list, so they are filtered here in Python;
that is fine for a catalog of a few hundred products.
"""

from .scoring import allergens
from .scoring.allergens import Avoid
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import ProductRow
from .models import ActiveClass, Category, Concern, Product, ProductOut, Profile, SkinType
from .repository import _to_model, localized_name
from .scoring import analyze
from .scoring import kb
from .scoring.analysis import ProductAnalysis
from .scoring.scorer import fit_details, fit_raw

Flag = Literal["fragrance", "drying_alcohol", "essential_oil", "comedogenic", "harsh_surfactant"]
Sort = Literal["name", "price_asc", "price_desc"]


def flags_of(a: ProductAnalysis) -> list[str]:
    return [
        name
        for name, present in (
            ("fragrance", a.fragrance),
            ("drying_alcohol", a.drying_alcohol),
            ("essential_oil", bool(a.essential_oils)),
            ("comedogenic", bool(a.comedogenic)),
            ("harsh_surfactant", bool(a.harsh_surfactants)),
        )
        if present
    ]


@dataclass
class Filters:
    q: str | None = None
    categories: list[Category] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    skin_type: SkinType | None = None
    concerns: list[Concern] = field(default_factory=list)
    actives: list[ActiveClass] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    min_price: int | None = None
    max_price: int | None = None
    sort: Sort = "name"
    avoid: Avoid = field(default_factory=Avoid)


def _base_query(f: Filters):
    stmt = select(ProductRow)
    if f.q:
        for term in kb.fold_vietnamese(f.q).split():
            stmt = stmt.where(ProductRow.search_text.contains(term, autoescape=True))
    if f.categories:
        stmt = stmt.where(ProductRow.category.in_([c.value for c in f.categories]))
    if f.brands:
        stmt = stmt.where(ProductRow.brand.in_(f.brands))
    if f.min_price is not None:
        stmt = stmt.where(ProductRow.price_vnd >= f.min_price)
    if f.max_price is not None:
        stmt = stmt.where(ProductRow.price_vnd <= f.max_price)
    return stmt


def _matches(p: Product, a: ProductAnalysis, f: Filters) -> bool:
    # Products with no stated skin types suit every skin type.
    if f.skin_type and p.skin_types and f.skin_type not in p.skin_types:
        return False
    classes = a.active_classes
    if f.actives and not set(f.actives) <= classes:
        return False
    for concern in f.concerns:
        if not classes & set(kb.CONCERN_ACTIVES[concern]):
            return False
    if f.exclude and set(f.exclude) & set(flags_of(a)):
        return False
    if f.avoid and allergens.find(p, f.avoid):
        return False
    return True


def _found(session: Session, f: Filters) -> list[Product]:
    rows = session.scalars(_base_query(f)).all()
    return [p for p in (_to_model(r) for r in rows) if _matches(p, analyze(p), f)]


def _by_name(p: Product) -> tuple[str, str]:
    return kb.fold_vietnamese(p.brand), kb.fold_vietnamese(localized_name(p))


def search(session: Session, f: Filters, limit: int, offset: int) -> tuple[list[Product], int]:
    found = _found(session, f)
    if f.sort == "name":
        found.sort(key=_by_name)
    else:
        missing = float("inf") if f.sort == "price_asc" else float("-inf")
        found.sort(key=lambda p: p.price_vnd if p.price_vnd is not None else missing, reverse=f.sort == "price_desc")
    return found[offset : offset + limit], len(found)


# ---------------------------------------------------------------- ranked for one person

MAX_FIT_NOTES = 3


class FitNote(BaseModel):
    delta: int
    text: str


class RankedProduct(ProductOut):
    """A catalog product with how well it suits one skin profile on its own (0-100)."""

    fit: int
    fit_grade: str
    fit_notes: list[FitNote]


class RankedProductPage(BaseModel):
    items: list[RankedProduct]
    total: int


def search_for(session: Session, f: Filters, profile: Profile, limit: int, offset: int) -> tuple[list[tuple[Product, int, list[tuple[int, str]]]], int]:
    """Products matching the filters, best fit for this profile first.

    Uses the same per-product fit as the routine score ("Skin fit"), so the number shown in the
    search list is the one the product gets once it is in the routine. Ties keep name order.
    """
    scored = [(p, *fit_details(analyze(p), profile)) for p in _found(session, f)]
    # Rank on the raw sum: two products can round to the same shown score and still differ.
    scored.sort(key=lambda item: (-fit_raw(item[2]), _by_name(item[0])))
    page = [(p, fit, sorted(notes, key=lambda n: -abs(n[0]))[:MAX_FIT_NOTES]) for p, fit, notes in scored[offset : offset + limit]]
    return page, len(scored)


class FacetCount(BaseModel):
    value: str
    count: int


class Facets(BaseModel):
    categories: list[FacetCount]
    brands: list[FacetCount]
    actives: list[FacetCount]
    min_price: int | None
    max_price: int | None


def facets(session: Session) -> Facets:
    """Options for the filter panel, counted over the whole catalog."""
    products = [_to_model(r) for r in session.scalars(select(ProductRow)).all()]
    cats: dict[str, int] = {}
    brands: dict[str, int] = {}
    actives: dict[str, int] = {}
    for p in products:
        cats[p.category.value] = cats.get(p.category.value, 0) + 1
        brands[p.brand] = brands.get(p.brand, 0) + 1
        for cls in analyze(p).active_classes:
            actives[cls.value] = actives.get(cls.value, 0) + 1
    prices = [p.price_vnd for p in products if p.price_vnd is not None]

    def ordered(d: dict[str, int], by_count: bool = False) -> list[FacetCount]:
        items = sorted(d.items(), key=(lambda kv: (-kv[1], kv[0])) if by_count else (lambda kv: kb.fold_vietnamese(kv[0])))
        return [FacetCount(value=k, count=v) for k, v in items]

    order = {c.value: i for i, c in enumerate(Category)}
    return Facets(
        categories=sorted((FacetCount(value=k, count=v) for k, v in cats.items()), key=lambda f: order[f.value]),
        brands=ordered(brands),
        actives=ordered(actives, by_count=True),
        min_price=min(prices) if prices else None,
        max_price=max(prices) if prices else None,
    )
