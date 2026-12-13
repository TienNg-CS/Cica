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
    ActiveDef("l ascorbic acid", A.vitamin_c, 2, exact=True),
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
    ActiveDef("zinc sulfate", A.zinc, 0),
    # added for the full Vietnamese catalog
    ActiveDef("sulfur", A.sulfur, 1, exact=True),
    ActiveDef("sulphur", A.sulfur, 1, exact=True),
    ActiveDef("colloidal sulfur", A.sulfur, 1),
    ActiveDef("bakuchiol", A.bakuchiol, 0),
    ActiveDef("kojic acid", A.kojic_acid, 1),
    ActiveDef("kojic dipalmitate", A.kojic_acid, 0),
    ActiveDef("isobutylamido thiazolyl resorcinol", A.thiamidol, 0),
    ActiveDef("thiamidol", A.thiamidol, 0),
    ActiveDef("glutathione", A.glutathione, 0),
    # From the AI advisor's 55-active table
    ActiveDef("idebenone", A.coq10, 1),
    ActiveDef("hydroxydecyl ubiquinone", A.coq10, 1),
    ActiveDef("ubiquinone", A.coq10, 0),
    ActiveDef("coenzyme q10", A.coq10, 0),
    ActiveDef("mercaptonicotinoyl glycine", A.melasyl, 0),
    ActiveDef("kaolin", A.clay, 0),
    ActiveDef("bentonite", A.clay, 0),
    ActiveDef("montmorillonite", A.clay, 0),
    ActiveDef("illite", A.clay, 0, exact=True),
    ActiveDef(" clay", A.clay, 0),
    ActiveDef("isopropyl methylphenol", A.ipmp, 0),
    ActiveDef("isopropylmethylphenol", A.ipmp, 0),
    ActiveDef("o-cymen-5-ol", A.ipmp, 0),
    ActiveDef("hypochlorous acid", A.hocl, 0),
    ActiveDef("nicotinamide mononucleotide", A.nad_nmn, 0),
    ActiveDef("nicotinamide adenine dinucleotide", A.nad_nmn, 0),
    ActiveDef("nicotinamide riboside", A.nad_nmn, 0),
    ActiveDef("phosphatidylcholine", A.liposome, 0),
    ActiveDef("hydrogenated lecithin", A.liposome, 0),
    ActiveDef("lysolecithin", A.liposome, 0),
    ActiveDef("liposome", A.liposome, 0),
    ActiveDef("phytonadione", A.vitamin_k, 0),
    ActiveDef("n-hydroxysuccinimide", A.vitamin_k, 0),
    ActiveDef("chrysin", A.vitamin_k, 0, exact=True),
    *[ActiveDef(f, A.uv_filter, 0) for f in (
        "zinc oxide", "titanium dioxide", "bis-ethylhexyloxyphenol methoxyphenyl triazine",
        "bisethylhexyloxyphenol methoxyphenyl triazine", "tris-biphenyl triazine",
        "methoxypropylamino cyclohexenylidene", "terephthalylidene dicamphor sulfonic acid",
        "diethylamino hydroxybenzoyl hexyl benzoate", "ethylhexyl triazone", "diethylhexyl butamido triazone",
        "ethylhexyl methoxycinnamate", "octinoxate", "butyl methoxydibenzoylmethane", "avobenzone",
        "octocrylene", "homosalate", "ethylhexyl salicylate", "octisalate", "drometrizole trisiloxane",
        "methylene bis-benzotriazolyl", "phenylbenzimidazole sulfonic acid", "polysilicone-15",
        "oxybenzone", "benzophenone-3", "4-methylbenzylidene camphor", "isoamyl p-methoxycinnamate",
        "disodium phenyl dibenzimidazole tetrasulfonate", "phenylene bis-diphenyltriazine",
    )],    # The rest of the AI advisor's 55-active table
    ActiveDef("ferulic acid", A.ferulic, 0),
    ActiveDef("phenylethyl resorcinol", A.symwhite, 1),
    ActiveDef("acetyl glucosamine", A.nag_astaxanthin, 0),
    ActiveDef("astaxanthin", A.nag_astaxanthin, 0),
    ActiveDef("haematococcus pluvialis", A.nag_astaxanthin, 0),
    ActiveDef("squalane", A.squalane, 0),
    ActiveDef("urea", A.urea_nmf, 0, exact=True),
    ActiveDef("hydroxyethyl urea", A.urea_nmf, 0, exact=True),
    ActiveDef("sodium pca", A.urea_nmf, 0, exact=True),
    ActiveDef("ectoin", A.ectoin, 0),
    ActiveDef("collagen", A.collagen, 0),
    ActiveDef("snail", A.snail, 0),
    ActiveDef("propolis", A.propolis_green_tea, 0),
    ActiveDef("camellia sinensis leaf", A.propolis_green_tea, 0),
    ActiveDef("melaleuca alternifolia", A.tea_tree_heartleaf, 0),
    ActiveDef("houttuynia cordata", A.tea_tree_heartleaf, 0),
    ActiveDef("galactomyces", A.ferment, 0),
    ActiveDef("bifida ferment", A.ferment, 0),
    ActiveDef("lactobacillus", A.ferment, 0),
    ActiveDef("saccharomyces", A.ferment, 0),
    ActiveDef("papain", A.enzyme, 1),
    ActiveDef("bromelain", A.enzyme, 1),
    ActiveDef("subtilisin", A.enzyme, 1),
    ActiveDef("protease", A.enzyme, 1),
    ActiveDef("hydrolyzed sponge", A.spicule, 2),
    ActiveDef("spicule", A.spicule, 2),
    ActiveDef("spongilla", A.spicule, 2),
    ActiveDef("sodium dna", A.pdrn, 0),
    ActiveDef("pdrn", A.pdrn, 0),
    ActiveDef("polydeoxyribonucleotide", A.pdrn, 0),
    ActiveDef("exosome", A.exosome, 0),
    ActiveDef("caffeine", A.caffeine, 0, exact=True),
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
    A.sulfur: 1,
    A.kojic_acid: 1,
}

# Actives strong enough that two products with them in one session is redundant.
STRONG_ACTIVES: set[A] = {A.retinoid, A.aha, A.bha, A.vitamin_c, A.benzoyl_peroxide}

# An AHA product at this strength or more is an at-home peel: once or twice a week, not nightly.
PEEL_AHA_PERCENT = 20

# Products named as a peel are peels when they carry an acid or a retinoid in a working amount,
# even without a stated strength ("The AHA BHA PHA LHA 35 Peel", "Peeling Solution"). Not the
# Korean "peeling gels" (cellulose gommage that rolls off), peel-off masks, daily pads or shots.
PEEL_NAME = re.compile(r"peel")
NOT_A_PEEL_NAME = re.compile(r"peeling gel|peeling jelly|peel-off|peel off|peeling pad|daily peel|peel shot|micro-peel|peeling booster")

# Actives that make skin more sensitive to sunlight.
PHOTOSENSITIZING: set[A] = {A.retinoid, A.aha, A.bha}

# Actives that only work well above about 1%, so a pinch near the end of a label (a pH adjuster,
# or an ingredient added for the name) is not a treatment and must not trigger conflicts:
# AHA/PHA work from about 4-5%, L-ascorbic acid from about 8%, benzoyl peroxide from 2.5%,
# sulfur from about 3%. Retinoids and BHA are left out on purpose: retinol works at 0.1-1% and
# salicylic acid at 0.5-2%, which is often listed after the preservative.
DOSE_DEPENDENT: set[A] = {A.aha, A.pha, A.vitamin_c, A.benzoyl_peroxide, A.sulfur, A.clay, A.uv_filter, A.tea_tree_heartleaf}
# (Clay, UV filters and oils only matter in a real amount: kaolin as a mattifier, titanium dioxide
# as a whitening pigment or a drop of oil at the end of a label are not a mask, a sunscreen or an oil.)

# Ingredients that are almost always used at 1% or less. Everything listed after the first of
# them on a label is present at about 1% or less too (INCI lists go by amount down to 1%).
ONE_PERCENT_MARKERS = (
    "phenoxyethanol",
    "ethylhexylglycerin",
    "chlorphenesin",
    "sodium benzoate",
    "potassium sorbate",
    "methylparaben",
    "propylparaben",
    "xanthan gum",
    "carbomer",
    "disodium edta",
    "tetrasodium edta",
    "parfum",
    "fragrance",
)


# A marker this close to the top means the label is not in order of amount (some local labels
# list thickeners second), so it says nothing about the 1% line.
MIN_LINE_POSITION = 3


def one_percent_line(ingredients: list[str]) -> int | None:
    """Index of the first ingredient that marks the ~1% line, or None if there is none."""
    for i, raw in enumerate(ingredients):
        if i < MIN_LINE_POSITION:
            continue
        ing = normalize_inci(raw)
        if any(ing.startswith(m) for m in ONE_PERCENT_MARKERS):
            return i
    return None


# Fallback for long labels without a recognisable marker (sunscreens list 40-60 ingredients):
# an acid or vitamin C used at a working strength sits near the top, never this far down.
TRACE_POSITION = 15


# The weakest vitamin A esters. Sunscreens and creams add them as antioxidants in small amounts;
# far down a label they are not a retinoid treatment (retinol or retinal there still counts).
WEAK_RETINOID_ESTERS = ("retinyl palmitate", "retinyl acetate")

# Exfoliants and retinoids inside a sunscreen (or a product sold with an SPF) are formulation
# amounts, not a treatment: an exfoliating acid at working strength needs a low pH that UV filters
# do not tolerate, and the sun-sensitivity they cause is covered by the product itself. Unless the
# label gives a strength, they don't make the sunscreen an exfoliant or a retinoid
# (e.g. lactic acid as a pH adjuster in EltaMD UV Clear, retinyl palmitate in a tinted SPF).
LOW_DOSE_IN_SUNSCREEN: set[A] = {A.retinoid, A.aha, A.bha, A.pha, A.vitamin_c, A.benzoyl_peroxide, A.sulfur}


def is_spf_product(category: str, name: str) -> bool:
    """A sunscreen, or another product sold with an SPF (a day cream SPF 30, a cushion...)."""
    return category == "sunscreen" or SPF_NAME.search(name.lower()) is not None


def is_trace(cls: A, position: int, line: int | None, declared: dict, raw: str, spf: bool = False) -> bool:
    """An active present only in a small amount, with no strength given anywhere: a dose-dependent
    active below the ~1% line (or very far down the list), a weak vitamin A ester likewise, or an
    exfoliant or retinoid in a sunscreen."""
    if cls in declared or inci_percent(raw) is not None:
        return False
    if spf and cls in LOW_DOSE_IN_SUNSCREEN:
        return True
    weak_ester = cls == A.retinoid and normalize_inci(raw).startswith(WEAK_RETINOID_ESTERS)
    if cls not in DOSE_DEPENDENT and not weak_ester:
        return False
    return (line is not None and position > line) or position >= TRACE_POSITION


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
    C.acne: [A.bha, A.benzoyl_peroxide, A.azelaic_acid, A.retinoid, A.niacinamide, A.zinc, A.sulfur, A.hydrocolloid, A.ipmp, A.hocl, A.propolis_green_tea, A.tea_tree_heartleaf],
    C.pores: [A.bha, A.niacinamide, A.retinoid, A.clay, A.peeling_gel, A.enzyme, A.spicule],
    C.dark_spots: [
        A.vitamin_c,
        A.vitamin_c_derivative,
        A.niacinamide,
        A.azelaic_acid,
        A.tranexamic_acid,
        A.arbutin,
        A.aha,
        A.retinoid,
        A.kojic_acid,
        A.thiamidol,
        A.glutathione,
        A.melasyl,
        A.ferulic,
        A.symwhite,
        A.nag_astaxanthin,
    ],
    C.dullness: [A.vitamin_c, A.vitamin_c_derivative, A.aha, A.pha, A.niacinamide, A.glutathione, A.coq10, A.nad_nmn, A.peeling_gel, A.nag_astaxanthin, A.ferment, A.enzyme, A.spicule],
    C.dehydration: [A.hyaluronic_acid, A.ceramide, A.panthenol, A.plant_oil, A.squalane, A.urea_nmf, A.ectoin, A.collagen, A.snail],
    C.aging: [A.retinoid, A.peptide, A.vitamin_c, A.aha, A.bakuchiol, A.coq10, A.nad_nmn, A.ferulic, A.collagen, A.pdrn, A.exosome],
    C.redness: [A.centella, A.azelaic_acid, A.panthenol, A.niacinamide, A.hocl, A.ectoin, A.propolis_green_tea, A.tea_tree_heartleaf, A.pdrn, A.exosome],
    C.oiliness: [A.niacinamide, A.zinc, A.bha, A.sulfur],
}


# A strength written into the label, e.g. "L Ascorbic Acid 15.0%", "Retinal 300ppm".
_PERCENT = re.compile(r"\s*(\d+(?:[.,]\d+)?)\s*(%|ppm)\s*$")


def normalize_inci(name: str) -> str:
    """Lowercase, drop parenthesised common names and a trailing strength, collapse whitespace."""
    name = re.sub(r"\s*\([^)]*\)", "", name.lower())
    name = _PERCENT.sub("", name)
    return re.sub(r"\s+", " ", name).strip()


def inci_percent(name: str) -> float | None:
    """The strength written after an ingredient on some labels, as a percentage."""
    m = _PERCENT.search(re.sub(r"\s*\([^)]*\)", "", name.lower()).strip())
    if not m:
        return None
    value = float(m.group(1).replace(",", "."))
    return value / 10_000 if m.group(2) == "ppm" else value


def match_active(ingredient: str) -> ActiveDef | None:
    for d in ACTIVE_DEFS:
        if (ingredient == d.pattern) if d.exact else (d.pattern in ingredient):
            return d
    return None


# Plant oils that soften and seal in moisture (not essential oils, mineral oil or oil-derived
# emulsifiers such as PEG-40 hydrogenated castor oil).
_PLANT_OIL_PARTS = ("seed oil", "kernel oil", "fruit oil", "nut oil", "germ oil", "olive oil", "jojoba", "argan", "marula", "rosehip", "squalane")


def is_plant_oil(ingredient: str) -> bool:
    if is_essential_oil(ingredient) or any(x in ingredient for x in ("peg-", "hydrogenated", "mineral", "paraffin", "ppg-", "sulfated")):
        return False
    return any(part in ingredient for part in _PLANT_OIL_PARTS)


# A plant oil counts as the product's own when it is among the first ingredients.
PLANT_OIL_TOP = 3
# "SPF 50", "SPF50+", "PA++++": sold as sun protection.
SPF_NAME = re.compile(r"spf\s*\d|pa\+")

# Detected from the product name, since their INCI is generic (cellulose gum, glycerin...).
PATCH_NAME = re.compile(r"patch|mieng dan|hydrocolloid")
PEELING_GEL_NAME = re.compile(r"peeling gel|peeling jelly|gommage")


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
