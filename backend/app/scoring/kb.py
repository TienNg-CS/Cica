"""Ingredient knowledge base.

Everything the scorer knows about ingredients lives here as plain data, so the
team can review and extend it without touching the scoring logic.

`points` is a rough irritation potential for a leave-on product at a typical
over-the-counter strength (0 = gentle, 4 = strong). It is a heuristic for
ranking routines, not a clinical measure.
"""

import re
import unicodedata
from dataclasses import dataclass

from ..models import ActiveClass as A
from ..models import Concern as C


@dataclass(frozen=True)
class ActiveDef:
    pattern: str
    cls: A
    points: float
    exact: bool = False


# Order matters: the first definition that matches an ingredient wins.
ACTIVE_DEFS: list[ActiveDef] = [
    # retinoids
    ActiveDef("adapalene", A.retinoid, 4),
    ActiveDef("retinaldehyde", A.retinoid, 4),
    ActiveDef("retinal", A.retinoid, 4, exact=True),
    ActiveDef("retinol", A.retinoid, 3),
    ActiveDef("hydroxypinacolone retinoate", A.retinoid, 2),
    ActiveDef("retinyl retinoate", A.retinoid, 2),
    ActiveDef("retinyl palmitate", A.retinoid, 1),
    # exfoliating acids
    ActiveDef("glycolic acid", A.aha, 3),
    ActiveDef("lactic acid", A.aha, 2),
    ActiveDef("mandelic acid", A.aha, 1),
    ActiveDef("capryloyl salicylic acid", A.bha, 2),
    ActiveDef("salicylic acid", A.bha, 2),
    ActiveDef("betaine salicylate", A.bha, 1),
    ActiveDef("gluconolactone", A.pha, 1),
    ActiveDef("lactobionic acid", A.pha, 1),
    # vitamin C: only pure L-ascorbic acid is treated as the strong form
    ActiveDef("ascorbic acid", A.vitamin_c, 2, exact=True),
    ActiveDef("l-ascorbic acid", A.vitamin_c, 2, exact=True),
    ActiveDef("ethyl ascorbic acid", A.vitamin_c_derivative, 0),
    ActiveDef("ascorbic acid 2-glucoside", A.vitamin_c_derivative, 0),
    ActiveDef("ascorbyl glucoside", A.vitamin_c_derivative, 0),
    ActiveDef("sodium ascorbyl phosphate", A.vitamin_c_derivative, 0),
    ActiveDef("magnesium ascorbyl phosphate", A.vitamin_c_derivative, 0),
    ActiveDef("tetrahexyldecyl ascorbate", A.vitamin_c_derivative, 0),
    ActiveDef("ascorbyl tetraisopalmitate", A.vitamin_c_derivative, 0),
    # other treatment actives
    ActiveDef("benzoyl peroxide", A.benzoyl_peroxide, 3),
    ActiveDef("potassium azeloyl diglycinate", A.azelaic_acid, 0),
    ActiveDef("azelaic acid", A.azelaic_acid, 1),
    ActiveDef("niacinamide", A.niacinamide, 0),
    ActiveDef("tranexamic acid", A.tranexamic_acid, 0),
    ActiveDef("arbutin", A.arbutin, 0),
    # supporting / soothing
    ActiveDef("hyaluronic acid", A.hyaluronic_acid, 0),
    ActiveDef("hyaluronate", A.hyaluronic_acid, 0),
    ActiveDef("ceramide", A.ceramide, 0),
    ActiveDef("centella asiatica", A.centella, 0),
    ActiveDef("madecassoside", A.centella, 0),
    ActiveDef("asiaticoside", A.centella, 0),
    ActiveDef("madecassic acid", A.centella, 0),
    ActiveDef("asiatic acid", A.centella, 0),
    ActiveDef("panthenol", A.panthenol, 0),
    ActiveDef("peptide", A.peptide, 0),
    ActiveDef("zinc pca", A.zinc, 0),
    ActiveDef("zinc gluconate", A.zinc, 0),
]

# Used when a product declares an active in `actives` that INCI matching missed.
DEFAULT_POINTS: dict[A, float] = {
    A.retinoid: 3,
    A.aha: 3,
    A.bha: 2,
    A.pha: 1,
    A.vitamin_c: 2,
    A.benzoyl_peroxide: 3,
    A.azelaic_acid: 1,
}

# Actives strong enough that two products with them in one session is redundant.
STRONG_ACTIVES: set[A] = {A.retinoid, A.aha, A.bha, A.vitamin_c, A.benzoyl_peroxide}

# Actives that make skin more sensitive to sunlight.
PHOTOSENSITIZING: set[A] = {A.retinoid, A.aha, A.bha}


def adjust_points(cls: A, base: float, percent: float | None) -> float:
    """Raise or lower irritation points when the strength is known."""
    if percent is None:
        return base
    if cls == A.niacinamide and percent >= 10:
        return 1
    if cls == A.aha and percent >= 10:
        return base + 1
    if cls == A.bha and percent > 2:
        return base + 1
    if cls == A.vitamin_c and percent >= 15:
        return base + 1
    if cls == A.retinoid:
        if percent >= 0.5:
            return base + 1
        if percent < 0.1:
            return max(base - 1, 1)
    if cls == A.benzoyl_peroxide and percent >= 5:
        return base + 1
    return base


FRAGRANCE = {"parfum", "fragrance", "aroma", "parfum/fragrance", "fragrance/parfum"}
FRAGRANCE_ALLERGENS = {
    "limonene",
    "linalool",
    "citronellol",
    "geraniol",
    "citral",
    "eugenol",
    "coumarin",
    "hexyl cinnamal",
    "benzyl salicylate",
    "alpha-isomethyl ionone",
}

# Simple (drying) alcohols. Fatty alcohols such as cetyl or cetearyl alcohol are fine.
DRYING_ALCOHOLS = {"alcohol", "alcohol denat", "alcohol denat.", "denatured alcohol", "ethanol", "isopropyl alcohol"}
# Only count a drying alcohol when it sits this high in the INCI list.
DRYING_ALCOHOL_MAX_POSITION = 10

ESSENTIAL_OIL_GENERA = [
    "lavandula",
    "melaleuca alternifolia",
    "mentha",
    "citrus",
    "eucalyptus",
    "rosmarinus officinalis",
    "cymbopogon",
    "pelargonium",
    "cananga odorata",
    "santalum",
    "origanum",
    "thymus",
    "cinnamomum",
    "salvia sclarea",
    # common names used on some labels
    "lemon",
    "grapefruit",
    "orange",
    "bergamot",
    "lavender",
    "tea tree",
    "peppermint",
    "rosemary",
    "lemongrass",
    "ylang",
]

COMEDOGENIC = [
    "cocos nucifera oil",
    "coconut oil",
    "isopropyl myristate",
    "isopropyl palmitate",
    "isopropyl isostearate",
    "myristyl myristate",
    "theobroma cacao seed butter",
    "cocoa butter",
    "triticum vulgare germ oil",
    "wheat germ oil",
    "laureth-4",
    "acetylated lanolin",
    "algae extract",
    "oleth-3",
]

HARSH_SURFACTANTS = ["sodium lauryl sulfate", "ammonium lauryl sulfate"]

# Which actives address which concern.
CONCERN_ACTIVES: dict[C, list[A]] = {
    C.acne: [A.bha, A.benzoyl_peroxide, A.azelaic_acid, A.retinoid, A.niacinamide, A.zinc],
    C.pores: [A.bha, A.niacinamide, A.retinoid],
    C.dark_spots: [
        A.vitamin_c,
        A.vitamin_c_derivative,
        A.niacinamide,
        A.azelaic_acid,
        A.tranexamic_acid,
        A.arbutin,
        A.aha,
        A.retinoid,
    ],
    C.dullness: [A.vitamin_c, A.vitamin_c_derivative, A.aha, A.pha, A.niacinamide],
    C.dehydration: [A.hyaluronic_acid, A.ceramide, A.panthenol],
    C.aging: [A.retinoid, A.peptide, A.vitamin_c, A.aha],
    C.redness: [A.centella, A.azelaic_acid, A.panthenol, A.niacinamide],
    C.oiliness: [A.niacinamide, A.zinc, A.bha],
}


def normalize_inci(name: str) -> str:
    """Lowercase, drop parenthesised common names, collapse whitespace."""
    name = re.sub(r"\s*\([^)]*\)", "", name.lower())
    return re.sub(r"\s+", " ", name).strip()


def match_active(ingredient: str) -> ActiveDef | None:
    for d in ACTIVE_DEFS:
        if (ingredient == d.pattern) if d.exact else (d.pattern in ingredient):
            return d
    return None


def is_essential_oil(ingredient: str) -> bool:
    return "oil" in ingredient and any(genus in ingredient for genus in ESSENTIAL_OIL_GENERA)


def is_drying_alcohol(ingredient: str) -> bool:
    return ingredient in DRYING_ALCOHOLS or ingredient.startswith("sd alcohol")


def fold_vietnamese(text: str) -> str:
    """'Bí Đao' -> 'bi dao'. Used for accent-insensitive product search."""
    text = text.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped.lower()).strip()
