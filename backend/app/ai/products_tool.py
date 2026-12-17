"""Live SQL Product Intelligence Tool for the Skincare AI Assistant (Cách 3 — Full).

Connects the AI directly to the live SQL product catalog (978 SKUs with Full INCI,
prices, textures, WebP thumbnails, and direct Shopee URLs) WITHOUT embedding volatile
catalog data into the RAG vector store:
  1. Live DB Product Search & Recommendation (category, brand, active, price, skin type,
     free-from flags, and automatic user Profile allergen/avoid filtering).
  2. Automatic Real-Product Suggestions attached to each step of CP-SAT Routine Cards.
  3. Full-INCI Single-Product Review & Multi-Product Head-to-Head Comparison + Conflict Audit.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import catalog, labels as L, repository
from ..db import ProductRow
from ..i18n import Lang, T
from ..models import ActiveClass, AllergenGroup, Category, Makeup, Product, Profile, Sensitivity, SkinType, Texture
from ..repository import _to_model, localized_name, localized_size
from ..scoring import allergens, analyze, kb
from ..scoring.allergens import Avoid
from ..scoring.analysis import ProductAnalysis
from ..scoring.table import TABLE_ID_TO_CLASS
from .knowledge import COMPARE_CUES, INTERACTION_CUES, detect_actives, has_cue
from .ml_dupe_finder import get_dupe_index, is_dupe_query
from .product_semantic import get_product_semantic_ranker
from .solver import LT_TO_CATEGORY

# ---------------------------------------------------------------------------
# Mappings between natural language, 55-active IDs, LT codes, and DB Enums
# ---------------------------------------------------------------------------

CATEGORY_CUES: list[tuple[Category, tuple[str, ...]]] = [
    (Category.makeup_remover, ("tay trang", "dau tay trang", "sap tay trang", "nuoc tay trang", "micellar", "makeup remover", "cleansing oil", "cleansing balm")),
    (Category.cleanser, ("sua rua mat", "srm", "rua mat", "cleanser", "gel rua mat", "bot rua mat", "facial wash", "face wash")),
    (Category.sunscreen, ("kem chong nang", "chong nang", "kcn", "sunscreen", "spf", "sunblock", "sunstick", "mang loc uv", "uv filter", "uv protection", "daily uv")),
    (Category.eye_cream, ("kem duong mat", "kem mat", "duong mat", "eye cream", "eye serum")),
    (Category.moisturizer, ("kem duong", "gel duong", "duong am", "sua duong", "lotion", "emulsion", "moisturizer", "moisturiser", "kem phuc hoi", "kem khoa am")),
    (Category.toner, ("toner", "nuoc hoa hong", "nuoc can bang", "toner pad")),
    (Category.essence, ("essence", "tinh chat nuoc", "first essence")),
    (Category.treatment, ("cham mun", "dac tri", "treatment", "tay te bao chet", "tay da chet", "exfoliant", "peel")),
    (Category.serum, ("serum", "ampoule", "tinh chat")),
]

TEXTURE_CUES: list[tuple[Texture, tuple[str, ...]]] = [
    (Texture.gel, ("dang gel", "ket cau gel", "gel texture", "gel-based")),
    (Texture.cream, ("dang kem", "ket cau kem", "cream texture")),
    (Texture.lotion, ("dang sua", "dang lotion", "ket cau lotion", "sua duong")),
    (Texture.liquid, ("dang nuoc", "ket cau long", "dang long", "watery")),
    (Texture.foam, ("dang bot", "ket cau bot", "tao bot")),
    (Texture.oil, ("dang dau", "ket cau dau")),
    (Texture.balm, ("dang sap", "dang balm", "ket cau balm")),
]

# Map 55-active solver IDs -> backend ActiveClass enum
# The one mapping of the 55-active table (scoring/table.py), shared with the scorer and the solver.
SOLVER_ID_TO_ACTIVE_CLASS: dict[int, ActiveClass] = TABLE_ID_TO_CLASS

# Extra ActiveClass cues not represented in the 55-active solver CSV (e.g. Kojic Acid)
EXTRA_ACTIVE_CLASS_CUES: list[tuple[ActiveClass, tuple[str, ...]]] = [
    (ActiveClass.kojic_acid, ("kojic acid", "kojic dipalmitate", "kojic")),
    (ActiveClass.thiamidol, ("thiamidol", "isobutylamido thiazolyl resorcinol")),
    (ActiveClass.bakuchiol, ("bakuchiol",)),
    (ActiveClass.glutathione, ("glutathione",)),
    (ActiveClass.sulfur, ("sulfur", "sulphur", "luu huynh")),
]

# Actives from the 55-active table (plus popular INCI actives) not mapped to ActiveClass enum,
# matched directly against Full INCI ingredients/names so users can still search products for them.
EXTRA_INCI_ACTIVES: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = [
    ("Ectoin", ("ectoin",), ("ectoin",)),
    ("Squalane", ("squalane",), ("squalane",)),
    ("Urea", ("urea",), ("urea",)),
    ("PDRN", ("pdrn", "ca hoi", "sodium dna"), ("sodium dna", "pdrn")),
    ("Exosome", ("exosome",), ("exosome",)),
    ("Ốc sên (Snail)", ("oc sen", "snail", "mucin"), ("snail secretion filtrate", "snail")),
    ("Collagen", ("collagen",), ("collagen",)),
    ("Ferulic Acid", ("ferulic",), ("ferulic",)),
    ("SymWhite 377", ("symwhite", "377"), ("phenylethyl resorcinol",)),
    ("Resveratrol", ("resveratrol",), ("resveratrol",)),
    ("Astaxanthin", ("astaxanthin",), ("astaxanthin",)),
    ("Keo ong (Propolis)", ("keo ong", "propolis"), ("propolis",)),
    ("Tràm trà (Tea Tree)", ("tram tra", "tea tree"), ("melaleuca", "tea tree")),
    ("Diếp cá (Heartleaf)", ("diep ca", "heartleaf"), ("houttuynia",)),
    ("Galactomyces", ("galactomyces",), ("galactomyces",)),
    ("Bifida", ("bifida",), ("bifida",)),
    ("Enzyme", ("enzyme", "papain", "bromelain"), ("papain", "bromelain")),
    ("Spicule (Vi kim)", ("spicule", "vi kim", "reedle"), ("hydrolyzed sponge", "spicule")),
    ("Caffeine", ("caffeine",), ("caffeine",)),
    ("Idebenone / CoQ10", ("coq10", "idebenone", "ubiquinone"), ("ubiquinone", "idebenone", "coq10", "hydroxydecyl ubiquinone")),
    ("Melasyl", ("melasyl",), ("melasyl", "2-mercaptonicotinoyl")),
    ("Đất sét khoáng", ("dat set", "kaolin", "bentonite", "clay"), ("kaolin", "bentonite", "montmorillonite", "dat set", "clay")),
    ("Hydrocolloid / Dán mụn", ("hydrocolloid", "dan mun", "mieng dan mun"), ("hydrocolloid", "acne pimple master patch", "clear fit master patch", "acne-clearing", "liquid patch")),
    ("IPPN / IPMP", ("ippn", "ipmp"), ("o-cymen-5-ol", "ipmp", "ippn", "isopropylmethylphenol")),
    ("HOCl", ("hocl", "hypochlorous"), ("hypochlorous", "hocl")),
    ("Bọc Liposome", ("liposome",), ("liposome", "phosphatidylcholine", "hydrogenated lecithin")),
    ("NAD+ & NMN", ("nad+", "nmn"), ("nicotinamide mononucleotide", "nicotinamide adenine", "nad+", "nmn")),
    ("Peeling Gel", ("peeling gel", "gommage"), ("peeling gel", "gommage")),
    ("Vitamin K / Haloxyl", ("haloxyl", "vitamin k"), ("phytonadione", "menadione", "haloxyl", "chrysin", "vitamin k")),
    ("Dầu thực vật", ("dau thuc vat", "facial oil", "dau duong"), ("simmondsia chinensis", "rosa canina", "argania spinosa", "sclerocarya birrea", "helianthus annuus seed oil", "prunus amygdalus dulcis oil", "camellia japonica seed oil", "persea gratissima oil")),
]


# Entries above that became active classes (scoring/kb.py detects them on every product).
INCI_LABEL_TO_CLASS: dict[str, ActiveClass] = {
    "Idebenone / CoQ10": ActiveClass.coq10,
    "Melasyl": ActiveClass.melasyl,
    "Đất sét khoáng": ActiveClass.clay,
    "Hydrocolloid / Dán mụn": ActiveClass.hydrocolloid,
    "IPPN / IPMP": ActiveClass.ipmp,
    "HOCl": ActiveClass.hocl,
    "Bọc Liposome": ActiveClass.liposome,
    "NAD+ & NMN": ActiveClass.nad_nmn,
    "Peeling Gel": ActiveClass.peeling_gel,
    "Vitamin K / Haloxyl": ActiveClass.vitamin_k,
    "Dầu thực vật": ActiveClass.plant_oil,
    "Ectoin": ActiveClass.ectoin,
    "Squalane": ActiveClass.squalane,
    "Urea": ActiveClass.urea_nmf,
    "PDRN": ActiveClass.pdrn,
    "Exosome": ActiveClass.exosome,
    "Ốc sên (Snail)": ActiveClass.snail,
    "Collagen": ActiveClass.collagen,
    "Ferulic Acid": ActiveClass.ferulic,
    "SymWhite 377": ActiveClass.symwhite,
    "Astaxanthin": ActiveClass.nag_astaxanthin,
    "Keo ong (Propolis)": ActiveClass.propolis_green_tea,
    "Tràm trà (Tea Tree)": ActiveClass.tea_tree_heartleaf,
    "Diếp cá (Heartleaf)": ActiveClass.tea_tree_heartleaf,
    "Galactomyces": ActiveClass.ferment,
    "Bifida": ActiveClass.ferment,
    "Enzyme": ActiveClass.enzyme,
    "Spicule (Vi kim)": ActiveClass.spicule,
    "Caffeine": ActiveClass.caffeine,
}


@functools.lru_cache(maxsize=2048)
def _analyze_signature(
    pid: str,
    ingredients: tuple[str, ...],
    actives: tuple[tuple[str, float | None], ...],
    name: str = "",
    category: str = "serum",
    texture: str | None = None,
) -> tuple[dict[ActiveClass, float], bool, tuple[str, ...], bool, tuple[str, ...], tuple[str, ...], tuple[str, ...], dict[ActiveClass, tuple[str, ...]]]:
    # Name, category and texture matter to the analysis too (patches and peeling gels are told by
    # name, UV filters count in sunscreens, oils in oil products), so they are part of the key.
    dummy = Product(
        id=pid,
        name=name or pid,
        brand="cached",
        category=Category(category),
        texture=texture,
        ingredients=list(ingredients),
        actives=[],
    )
    from ..models import ActiveSpec

    dummy.actives = [ActiveSpec(name=ActiveClass(n), percent=pct) for n, pct in actives]
    a = analyze(dummy)
    return (
        dict(a.actives),
        a.fragrance,
        tuple(a.fragrance_allergens),
        a.drying_alcohol,
        tuple(a.essential_oils),
        tuple(a.comedogenic),
        tuple(a.harsh_surfactants),
        {k: tuple(v) for k, v in a.trace_actives.items()},
    )


def _analyze_cached(p: Product) -> ProductAnalysis:
    acts, frag, frag_all, dry_alc, eo, comedo, sls, traces = _analyze_signature(
        p.id,
        tuple(p.ingredients),
        tuple((a.name.value, a.percent) for a in p.actives),
        p.name,
        p.category.value,
        p.texture.value if p.texture else None,
    )
    return ProductAnalysis(
        product=p,
        actives=dict(acts),
        fragrance=frag,
        fragrance_allergens=list(frag_all),
        drying_alcohol=dry_alc,
        essential_oils=list(eo),
        comedogenic=list(comedo),
        harsh_surfactants=list(sls),
        trace_actives={k: list(v) for k, v in traces.items()},
    )

BRAND_SHORT_ALIASES: dict[str, str] = {
    "lrp": "La Roche-Posay",
    "la roche posay": "La Roche-Posay",
    "laroche posay": "La Roche-Posay",
    "paula choice": "Paula's Choice",
    "paulas choice": "Paula's Choice",
    "pc bha": "Paula's Choice",
    "the ordinary": "The Ordinary",
    "loreal": "L'Oréal Paris",
    "l'oreal": "L'Oréal Paris",
    "cerave": "CeraVe",
    "anessa": "Anessa",
    "obagi": "Obagi",
    "cosrx": "COSRX",
    "cocoon": "Cocoon",
    "bioderma": "Bioderma",
    "hada labo": "Hada Labo",
    "skin1004": "SKIN1004",
    "drceutics": "DrCeutics",
    "klairs": "Dear, Klairs",
    "dear klairs": "Dear, Klairs",
    "babe": "Babé",
    "oh oh": "oh!oh!",
    "oh!oh!": "oh!oh!",
    "svr": "SVR",
    "cetaphil": "Cetaphil",
    "simple": "Simple",
    "eucerin": "Eucerin",
    "vichy": "Vichy",
    "murad": "Murad",
    "medicube": "Medicube",
    "torriden": "Torriden",
    "round lab": "Round Lab",
    "innisfree": "Innisfree",
    "kiehls": "Kiehl's",
    "kiehl's": "Kiehl's",
    "some by mi": "Some By Mi",
    "neutrogena": "Neutrogena",
    "garnier": "Garnier",
    "senka": "Senka",
    "biore": "Bioré",
    "skin aqua": "Skin Aqua",
    "martiderm": "MartiDerm",
    "skinceuticals": "SkinCeuticals",
    "vt": "VT Cosmetics",
    "vt cosmetics": "VT Cosmetics",
    "real barrier": "Real Barrier",
    "face reality": "Face Reality",
    "eqqualberry": "EQQUALBERRY",
    "banobagi": "Banobagi",
    "tower 28": "Tower 28",
    "kate somerville": "Kate Somerville",
    "zo skin health": "ZO Skin Health",
    "secret key": "Secret Key",
}

FLAG_LABELS_VI: dict[str, str] = {
    "fragrance": "Có hương liệu",
    "drying_alcohol": "Có cồn khô đầu bảng",
    "essential_oil": "Có tinh dầu",
    "comedogenic": "Có chất dễ bít tắc",
    "harsh_surfactant": "Chất tẩy rửa mạnh (SLS)",
}

FLAG_LABELS_EN: dict[str, str] = {
    "fragrance": "Contains fragrance",
    "drying_alcohol": "High drying alcohol",
    "essential_oil": "Contains essential oils",
    "comedogenic": "Potentially comedogenic",
    "harsh_surfactant": "Harsh surfactant (SLS)",
}

# Known active pair conflicts for multi-product INCI check
ACTIVE_CONFLICT_PAIRS: dict[frozenset[ActiveClass], tuple[str, str]] = {
    frozenset({ActiveClass.retinoid, ActiveClass.aha}): (
        "Retinoid + AHA cùng buổi dễ làm quá tải bong rát hàng rào da — nên tách cách tối (Skin Cycling).",
        "Retinoid + AHA in the same evening increases barrier irritation — alternate nights.",
    ),
    frozenset({ActiveClass.retinoid, ActiveClass.bha}): (
        "Retinoid + BHA cùng buổi tăng nguy cơ khô đỏ — nên tách BHA sáng / Retinoid tối hoặc cách tối.",
        "Retinoid + BHA together raises dryness/redness risk — split AM/PM or alternate nights.",
    ),
    frozenset({ActiveClass.retinoid, ActiveClass.benzoyl_peroxide}): (
        "Benzoyl Peroxide có thể oxy hóa làm giảm hiệu quả Retinol và tăng kích ứng — dùng BPO sáng/chấm điểm, Retinoid tối riêng.",
        "Benzoyl Peroxide can oxidize Retinol and amplify irritation — separate AM/PM or alternate nights.",
    ),
    frozenset({ActiveClass.vitamin_c, ActiveClass.benzoyl_peroxide}): (
        "Benzoyl Peroxide oxy hóa trực tiếp Vitamin C — tách hẳn sáng (Vit C) và tối (BPO).",
        "Benzoyl Peroxide oxidizes Vitamin C — keep Vitamin C in AM and BPO in PM.",
    ),
    frozenset({ActiveClass.aha, ActiveClass.bha}): (
        "Chồng 2 sản phẩm AHA + BHA cùng buổi dễ tẩy sừng quá mức — chỉ giữ 1 sản phẩm tẩy TBC mỗi buổi.",
        "Stacking separate AHA + BHA products in one session risks over-exfoliation.",
    ),
}


@dataclass
class ParsedProductQuery:
    categories: list[Category] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    actives: list[ActiveClass] = field(default_factory=list)
    skin_type: SkinType | None = None
    max_price: int | None = None
    min_price: int | None = None
    exclude_flags: list[str] = field(default_factory=list)
    gentle_preferred: bool = False
    is_compare: bool = False
    is_audit_or_review: bool = False
    is_combine_check: bool = False
    is_dupe: bool = False
    cheaper_only: bool = False
    raw_terms: list[str] = field(default_factory=list)
    wants_mask: bool = False
    wants_patch: bool = False
    wants_exfoliant: bool = False
    wants_lip: bool = False
    wants_lash: bool = False
    textures: list[Texture] = field(default_factory=list)
    inci_terms: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)
    actives_any: bool = False


# Masks are filed under other categories (mostly moisturizer); they are recommended only when asked for.
MASK_CUES = ["mat na", "mask", "masque", "sheet mask", "sleeping mask", "clay mask", "wash off pack"]
# "mask" also inside one word ("ActiveMask", "SleepingMask"); the rest only as whole words.
_MASK_NAME = re.compile(r"mask|\b(?:masque|mat na|pack|mieng dan|clear kit|medical dressing)\b")


# Lip balms/scrubs (stored under moisturizer) and lash serums (stored under eye_cream) should only appear when asked for.
LIP_CUES = ["son duong", "duong moi", "tay da chet moi", "mat na moi", "lip balm", "lip mask", "lip scrub", "lip care", "lip essence", "moi kho", "nut ne moi"]
_LIP_NAME = re.compile(r"\b(?:lip|lips|lipcerin|levres|son duong|duong moi|ngu moi|chet moi)\b")

LASH_CUES = ["duong mi", "moc mi", "eyelash", "lash serum"]
_LASH_NAME = re.compile(r"\b(?:eyelash|duong mi)\b")


EXFOLIANT_CUES = ["tay te bao chet", "tay da chet", "tay tbc", "exfoliant", "exfoliate", "exfoliating", "peel", "peeling", "gommage"]
_EXFOLIANT_NAME = re.compile(r"\b(?:peel\w*|gommage|exfoliat\w*|tay (?:te bao|da) chet|scrub)\b")


_SPOT_NAME = re.compile(r"\b(?:spot|cham|ngua mun|sealing|acne gel|gel for acne|trouble|mieng dan|patch)\b")


def is_exfoliant(product: Product, analysis: ProductAnalysis) -> bool:
    name = kb.fold_vietnamese(product.name)
    if _EXFOLIANT_NAME.search(name):
        return True
    has_acid = bool({ActiveClass.aha, ActiveClass.bha, ActiveClass.pha} & set(analysis.active_classes))
    return has_acid and _SPOT_NAME.search(name) is None


def is_mask(product: Product) -> bool:
    """Masks and patches: kept out of everyday product suggestions."""
    return _MASK_NAME.search(kb.fold_vietnamese(product.name)) is not None


def is_lip_care(product: Product) -> bool:
    """Lip balms, lip masks and lip scrubs: kept out of face moisturizer suggestions."""
    return _LIP_NAME.search(kb.fold_vietnamese(product.name)) is not None


def is_lash_care(product: Product) -> bool:
    """Eyelash serums: kept out of under-eye cream suggestions."""
    return _LASH_NAME.search(kb.fold_vietnamese(product.name)) is not None


_PATCH_NAME = re.compile(r"\b(?:mieng dan|patch|patches)\b")


def is_patch(product: Product) -> bool:
    """Pimple patches: not what someone asking for a face mask wants either."""
    return _PATCH_NAME.search(kb.fold_vietnamese(product.name)) is not None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _lbl(mapping: Any, key: Any, fallback: str, lang: Lang = "vi") -> str:
    try:
        val = mapping[key]
    except KeyError:
        return fallback
    if isinstance(val, tuple):
        return val[1] if lang == "en" and len(val) > 1 else val[0]
    return str(val)


def _format_vnd(price: int | None) -> str:
    if price is None:
        return "Liên hệ"
    return f"{price:,}đ".replace(",", ".")


def _load_all_products(session: Session | None, user_id: int | None = None) -> list[Product]:
    if session is None:
        from .. import repository

        return repository.load_seed()
    items = [_to_model(r) for r in session.scalars(select(ProductRow)).all()]
    if user_id is not None:
        from .. import user_products

        items.extend(user_products.list_for(session, user_id))
    return items


def _extract_brands(folded: str, catalog_brands: list[str]) -> list[str]:
    found: list[str] = []
    # Map folded brand -> canonical brand in DB
    db_by_folded: dict[str, str] = {}
    for b in catalog_brands:
        fb = kb.fold_vietnamese(b).strip()
        if fb:
            db_by_folded[fb] = b
            # Also store punctuation-stripped variant (e.g. "paulas choice", "la roche posay")
            plain = re.sub(r"[^a-z0-9\s]", " ", fb)
            plain = " ".join(plain.split())
            if plain:
                db_by_folded[plain] = b

    folded_plain = " ".join(re.sub(r"[^a-z0-9\s]", " ", folded).split())

    # 1. Exact short aliases
    for alias, canonical in BRAND_SHORT_ALIASES.items():
        alias_plain = " ".join(re.sub(r"[^a-z0-9\s]", " ", kb.fold_vietnamese(alias)).split())
        if re.search(rf"(?<![a-z0-9]){re.escape(alias_plain)}(?![a-z0-9])", folded_plain):
            # Resolve to actual DB casing if present
            canon_key = " ".join(re.sub(r"[^a-z0-9\s]", " ", kb.fold_vietnamese(canonical)).split())
            resolved = db_by_folded.get(canon_key, canonical)
            if resolved not in found:
                found.append(resolved)

    # 2. Direct scan over all DB brands (longest first to avoid partial collisions)
    for fb, canonical in sorted(db_by_folded.items(), key=lambda kv: -len(kv[0])):
        if len(fb) < 3:
            continue
        if canonical in found:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(fb)}(?![a-z0-9])", folded_plain):
            found.append(canonical)

    # 2b. First-token match for multi-word brands (e.g. 'revision' -> 'Revision Skincare')
    if not found:
        from .knowledge import _COMMON_NON_BRAND_WORDS

        for fb, canonical in sorted(db_by_folded.items(), key=lambda kv: -len(kv[0])):
            parts = fb.split()
            if len(parts) >= 2 and len(parts[0]) >= 5 and parts[0] not in _COMMON_NON_BRAND_WORDS:
                if re.search(rf"(?<![a-z0-9]){re.escape(parts[0])}(?![a-z0-9])", folded_plain):
                    if canonical not in found:
                        found.append(canonical)

    # 3. 1-edit-distance fuzzy match for single-word brands (len >= 5), e.g. 'bibola' -> 'Bibala'
    if not found:
        _fuzzy_stop = {
            "khong", "duong", "chong", "thang", "nhung", "thanh", "trong", "nguoi",
            "nhieu", "truoc", "nhung", "serum", "toner", "clean", "cream", "water",
            "suaruamat", "kemduong", "taytrang",
        }
        q_words = [w for w in folded_plain.split() if len(w) >= 5 and w not in _fuzzy_stop]
        if q_words:
            single_brands = [
                (fb, canonical)
                for fb, canonical in db_by_folded.items()
                if " " not in fb and len(fb) >= 5
            ]
            for qw in q_words:
                for fb, canonical in single_brands:
                    if abs(len(qw) - len(fb)) > 1:
                        continue
                    # Fast 1-edit-distance check (sub / ins / del)
                    if len(qw) == len(fb):
                        diffs = sum(1 for a, b in zip(qw, fb) if a != b)
                        if diffs == 1 and qw[0] == fb[0]:
                            found.append(canonical)
                            break
                    else:
                        shorter, longer = (qw, fb) if len(qw) < len(fb) else (fb, qw)
                        if shorter[0] != longer[0]:
                            continue
                        i = j = edits = 0
                        while i < len(shorter) and j < len(longer):
                            if shorter[i] == longer[j]:
                                i += 1
                                j += 1
                            else:
                                edits += 1
                                if edits > 1:
                                    break
                                j += 1
                        if edits <= 1:
                            found.append(canonical)
                            break
                if found:
                    break

    return found


def _extract_price_bounds(folded: str) -> tuple[int | None, int | None]:
    min_p: int | None = None
    max_p: int | None = None

    # Range: "tu 200k den 500k" / "200k - 400k"
    m_range = re.search(r"(\d+)\s*(?:k|nghin|ngan)\s*(?:den|toi|-|~)\s*(\d+)\s*(?:k|nghin|ngan)\b", folded)
    if m_range:
        a, b = int(m_range.group(1)) * 1000, int(m_range.group(2)) * 1000
        return min(a, b), max(a, b)

    # Max price: "duoi 300k", "duoi 450 nghin", "< 500k", "tam 400k", "duoi 1 trieu", "khong qua 350k"
    m_max_tr = re.search(r"(?:duoi|khong qua|toi da|<=|<|tam|khoang)\s*(\d+(?:[.,]\d+)?)\s*(?:trieu|tr)\b", folded)
    if m_max_tr:
        max_p = int(float(m_max_tr.group(1).replace(",", ".")) * 1_000_000)
    else:
        m_max_k = re.search(r"(?:duoi|khong qua|toi da|<=|<|tam|khoang|under|below)\s*(\d+)\s*(?:k|nghin|ngan)\b", folded)
        if m_max_k:
            max_p = int(m_max_k.group(1)) * 1000
        elif re.search(r"\b(gia re|binh dan|hoc sinh|sinh vien|tiet kiem|budget friendly|affordable)\b", folded):
            max_p = 350_000

    # Min price: "tren 500k"
    m_min_k = re.search(r"(?:tren|tu|>=|>|over)\s*(\d+)\s*(?:k|nghin|ngan)\b", folded)
    if m_min_k and max_p is None:
        min_p = int(m_min_k.group(1)) * 1000

    return min_p, max_p


def parse_product_query(
    message: str,
    catalog_brands: list[str],
    profile: Profile | None = None,
) -> ParsedProductQuery:
    folded = kb.fold_vietnamese(message)
    pq = ParsedProductQuery()

    # Categories ('kem dưỡng mắt' contains 'kem dưỡng' -> strip moisturizer when eye_cream matched on eye phrase)
    for cat, cues in CATEGORY_CUES:
        if has_cue(list(cues), folded):
            if cat not in pq.categories:
                pq.categories.append(cat)
    if Category.eye_cream in pq.categories and Category.moisturizer in pq.categories:
        without_eye = re.sub(r"\b(?:kem duong mat|duong mat|kem mat)\b", " ", folded)
        moist_cues = next(list(cues) for cat, cues in CATEGORY_CUES if cat == Category.moisturizer)
        if not has_cue(moist_cues, without_eye):
            pq.categories.remove(Category.moisturizer)

    # Explicit texture cues ("dạng gel", "kết cấu kem", ...)
    for tex, cues in TEXTURE_CUES:
        if has_cue(list(cues), folded) and tex not in pq.textures:
            pq.textures.append(tex)

    pq.wants_mask = has_cue(MASK_CUES, folded)
    pq.wants_patch = has_cue(["dan mun", "mieng dan mun", "hydrocolloid", "pimple patch", "acne patch"], folded)
    if not pq.categories and not pq.wants_mask and has_cue(["dat set", "kaolin", "bentonite", "clay"], folded):
        # 'Tìm đất sét khoáng' usually means clay wash-off masks even without saying 'mặt nạ'.
        pq.wants_mask = True
    pq.wants_exfoliant = has_cue(EXFOLIANT_CUES, folded)
    pq.wants_lip = has_cue(LIP_CUES, folded)
    pq.wants_lash = has_cue(LASH_CUES, folded)

    # Brands from live catalog
    pq.brands = _extract_brands(folded, catalog_brands)

    # Actives (reuse 55-active detector + extra catalog ActiveClass cues like Kojic Acid)
    for aid in detect_actives(message):
        cls = SOLVER_ID_TO_ACTIVE_CLASS.get(aid)
        if cls and cls not in pq.actives:
            pq.actives.append(cls)
    for cls, cues in EXTRA_ACTIVE_CLASS_CUES:
        if has_cue(list(cues), folded) and cls not in pq.actives:
            pq.actives.append(cls)
    for label_txt, cues, inci_keys in EXTRA_INCI_ACTIVES:
        # Now an active class of its own: matching the class is enough, don't also demand the cue words.
        if INCI_LABEL_TO_CLASS.get(label_txt) in pq.actives:
            continue
        if has_cue(list(cues), folded):
            entry = (label_txt, inci_keys)
            if entry not in pq.inci_terms:
                pq.inci_terms.append(entry)
    pq.actives_any = bool(re.search(r"\b(?:hoac|hay|or)\b", folded))

    # Skin type (message overrides profile; guard 'da đầu' scalp vs 'da dầu' oily skin)
    folded_face = re.sub(r"\bda\s+đầu\b", " ", message.lower())
    folded_face = kb.fold_vietnamese(folded_face)
    if re.search(r"\b(da dau|nhon|oily|grease[- ]?prone|greasy)\b", folded_face):
        pq.skin_type = SkinType.oily
    elif re.search(r"\b(da kho|dry skin|dry)\b", folded_face):
        pq.skin_type = SkinType.dry
    elif re.search(r"\b(hon hop|combination)\b", folded_face):
        pq.skin_type = SkinType.combination
    elif re.search(r"\b(da thuong|normal)\b", folded_face):
        pq.skin_type = SkinType.normal
    elif profile is not None:
        pq.skin_type = profile.skin_type

    # Price bounds
    pq.min_price, pq.max_price = _extract_price_bounds(folded)

    # Free-from / exclude flags from text + profile
    if re.search(
        r"\b(khong (?:chua )?(?:huong lieu|mui thom|mui|chat tao mui)|fragrance[- ]?free|unscented|without fragrance|no fragrance)\b",
        folded,
    ) or (profile and profile.avoid_fragrance):
        pq.exclude_flags.append("fragrance")
    if re.search(r"\b(khong (?:chua )?con|alcohol[- ]?free|without alcohol|no alcohol|bo het.*con kho|loai bo.*con kho|tranh.*con kho)\b", folded):
        pq.exclude_flags.append("drying_alcohol")
    if re.search(r"\b(khong (?:chua )?tinh dau|essential oil[- ]?free|without essential oils?)\b", folded):
        pq.exclude_flags.append("essential_oil")
    if re.search(r"\b(khong (?:chua )?(?:chat tay rua )?(?:sls|sulfate)|sulfate[- ]?free|without sulfates?)\b", folded):
        pq.exclude_flags.append("harsh_surfactant")
    if re.search(r"\b(khong (?:chua )?bit tac|non[- ]?comedogenic)\b", folded):
        pq.exclude_flags.append("comedogenic")

    if re.search(r"\b(diu nhe|nhay cam|sensitive|lanh tinh|em diu)\b", folded) or (
        profile and profile.sensitivity in (Sensitivity.medium, Sensitivity.high)
    ):
        pq.gentle_preferred = True

    pq.is_compare = has_cue(COMPARE_CUES, folded) or len(pq.brands) >= 2
    pq.is_combine_check = has_cue(INTERACTION_CUES, folded)
    pq.is_dupe = is_dupe_query(folded)
    pq.cheaper_only = bool(re.search(r"\b(re hon|cheaper|gia mem hon|tiet kiem hon)\b", folded))
    pq.is_audit_or_review = any(
        c in folded
        for c in (
            "review",
            "danh gia",
            "bang thanh phan",
            "check inci",
            "soi inci",
            "co hop",
            "co tot khong",
            "co gay bit tac",
            "co gay mun",
            "co con khong",
            "co con kho",
            "co huong lieu",
            "gia bao nhieu",
            "bao nhieu tien",
            "gia may",
            "kiem tra san pham",
            "phan tich",
        )
    )

    # Extract significant tokens for fuzzy product-name matching (e.g. "foaming", "effaclar", "b5", "2%")
    stop = {
        "sua", "rua", "mat", "kem", "chong", "nang", "duong", "am", "tay", "trang",
        "serum", "toner", "cho", "da", "dau", "kho", "nhay", "cam", "hon", "hop",
        "cua", "voi", "hay", "la", "co", "khong", "tot", "hop", "minh", "to", "giup",
        "check", "review", "so", "sanh", "tim", "goi", "y", "san", "pham", "chai",
        "nao", "duoi", "tren", "tam", "bang", "thanh", "phan", "inci", "dung", "chung",
        "on", "gay", "bit", "tac", "mun", "tham", "nam", "sang", "mua", "nen", "loai",
        "kiem", "tra", "phan", "tich", "gia", "re", "huong", "lieu", "con", "cau", "oi",
        "cac", "nhung", "mon", "tuyp", "phu",
    }
    tokens = re.findall(r"[a-z0-9]+", folded)
    brand_tokens = {
        tok
        for b in pq.brands
        for tok in re.findall(r"[a-z0-9]+", kb.fold_vietnamese(b))
    }
    pq.raw_terms = [
        t for t in tokens
        if len(t) >= 2 and t not in stop and t not in brand_tokens and not re.fullmatch(r"\d+k", t)
    ]

    return pq


def _score_product_fit(
    product: Product,
    analysis: ProductAnalysis,
    profile: Profile | None,
    *,
    skin_type: SkinType | None = None,
    sensitivity: Sensitivity | None = None,
    avoid: Avoid | None = None,
    max_price: int | None = None,
    preferred_actives: list[ActiveClass] | None = None,
    exclude_flags: list[str] | None = None,
    gentle_preferred: bool = False,
    has_barrier_damage: bool = False,
    has_fungal_acne: bool = False,
    lang: Lang = "vi",
) -> tuple[int, list[str], list[str]]:
    """Return (fit_score 0..100, fit_reasons, allergen_warnings).

    The skin-fit part is the routine builder's own judgement (scoring.scorer.fit_details):
    skin type and climate against the texture, fragrance, drying alcohol, SLS, pore-clogging
    ingredients and strong actives for the person's sensitivity and experience, and the concerns
    a product helps with. Keeping one source means a product the builder marks as heavy for humid
    heat is not recommended by the assistant as a perfect match. Only what is specific to a
    product search is added here: the avoid list typed in the chat, fungal acne, barrier care,
    the active asked for and the price.
    """
    from ..i18n import use_lang
    from ..scoring.scorer import fit_details

    base = profile or Profile(skin_type=skin_type or SkinType.normal)
    patch: dict[str, Any] = {
        # The avoid list is checked below with the chat's own list (it can add to the profile's).
        "allergens": [],
        "avoid_actives": [],
        "avoid_ingredients": [],
    }
    if skin_type:
        patch["skin_type"] = skin_type
    if sensitivity:
        patch["sensitivity"] = sensitivity
    if exclude_flags and "fragrance" in exclude_flags:
        patch["avoid_fragrance"] = True
    eff = base.model_copy(update=patch)
    eff_avoid = avoid if avoid is not None else (Avoid.of(profile) if profile else Avoid())
    flags = catalog.flags_of(analysis)

    with use_lang(lang):
        _, notes = fit_details(analysis, eff)
    # Same pluses and minuses as the builder, on this search's own scale (from 60, unclamped until
    # the end) so the best matches still rank apart instead of all reaching 100.
    score = 60 + sum(d for d, _ in notes)
    reasons = [r for d, r in sorted(notes, key=lambda n: -n[0]) if d > 0]
    warnings = [r for d, r in sorted(notes, key=lambda n: n[0]) if d < 0]

    # 1. Allergen / Avoid check (highest weight!)
    hits = allergens.find(product, eff_avoid) if eff_avoid else []
    if hits:
        score -= 40
        warn_str = allergens.summary(hits)
        warnings.insert(0,
            f"Chứa chất trong danh sách tránh của bạn: {warn_str}"
            if lang == "vi"
            else f"Contains items on your avoid list: {warn_str}"
        )

    # 2. Fungal acne and a damaged barrier (not part of the skin profile)
    if has_fungal_acne and (product.texture and product.texture.value == "oil"):
        score -= 35
        warnings.insert(0, "Dạng dầu dễ làm nặng thêm mụn nấm Malassezia" if lang == "vi" else "Oil texture can worsen Malassezia fungal acne")
    if has_barrier_damage or eff.sensitivity == Sensitivity.high or gentle_preferred:
        if not flags:
            score += 8
            reasons.append("Công thức dịu nhẹ, không hương liệu/cồn khô/SLS" if lang == "vi" else "Gentle formula without common irritant flags")
        elif has_barrier_damage:
            score -= 10

    # 3. The active asked for
    if preferred_actives:
        matched = [cls for cls in preferred_actives if cls in analysis.active_classes]
        if matched:
            score += 12
            labels = ", ".join(_lbl(L.ACTIVE, c, c.value, lang) for c in matched[:3])
            reasons.insert(0, f"Chứa đúng hoạt chất cần tìm: {labels}" if lang == "vi" else f"Contains target active(s): {labels}")

    # 4. Price fit
    if max_price is not None and product.price_vnd is not None:
        if product.price_vnd <= max_price:
            score += 5
            reasons.append(f"Nằm gọn trong ngân sách ({_format_vnd(product.price_vnd)})" if lang == "vi" else f"Within budget ({_format_vnd(product.price_vnd)})")
        else:
            score -= 15

    if not reasons and analysis.active_classes:
        top_act = ", ".join(_lbl(L.ACTIVE, c, c.value, lang) for c in list(analysis.active_classes)[:3])
        reasons.append(f"Hoạt chất nổi bật: {top_act}" if lang == "vi" else f"Key actives: {top_act}")
    if not reasons and not flags:
        reasons.append("Bảng thành phần sạch, ít nguy cơ kích ứng" if lang == "vi" else "Clean INCI with low irritation load")

    return max(0, min(100, score)), reasons[:3], warnings[:3]


def to_product_card_dict(
    product: Product,
    analysis: ProductAnalysis,
    *,
    fit_score: int,
    fit_reasons: list[str],
    allergen_warnings: list[str],
    lang: Lang = "vi",
    step_lt: str | None = None,
    dupe_similarity: int | None = None,
    dupe_of: str | None = None,
    shared_ingredients: list[str] | None = None,
    price_savings_vnd: int | None = None,
) -> dict[str, Any]:
    flags = catalog.flags_of(analysis)
    fmap = FLAG_LABELS_VI if lang == "vi" else FLAG_LABELS_EN
    return {
        "id": product.id,
        "name": localized_name(product, lang),
        "brand": product.brand,
        "category": product.category.value,
        "category_label": _lbl(L.CATEGORY, product.category, product.category.value, lang),
        "texture": product.texture.value if product.texture else None,
        "price_vnd": product.price_vnd,
        "size": localized_size(product, lang),
        "image_url": product.image_url,
        "shopee_url": product.shopee_url,
        "source_url": product.source_url,
        "active_classes": [_lbl(L.ACTIVE, c, c.value, lang) for c in sorted(analysis.active_classes, key=lambda x: x.value)][:5],
        "flags": flags,
        "flag_labels": [fmap.get(f, f) for f in flags],
        "allergen_warnings": allergen_warnings,
        "fit_score": fit_score,
        "fit_reasons": fit_reasons,
        "inci_count": len(product.ingredients),
        "step_lt": step_lt,
        "dupe_similarity": dupe_similarity,
        "dupe_of": dupe_of,
        "shared_ingredients": shared_ingredients or [],
        "price_savings_vnd": price_savings_vnd,
    }


# ---------------------------------------------------------------------------
# Feature 1 & 3: Chat Product Search + Full-INCI Review & Comparison
# ---------------------------------------------------------------------------


def _match_specific_products(
    products: list[Product],
    pq: ParsedProductQuery,
) -> list[Product]:
    """Find best matching specific product(s) by brand + category + name tokens."""
    scored: list[tuple[float, Product]] = []
    for p in products:
        score = 0.0
        if pq.brands:
            if p.brand in pq.brands:
                score += 6.0
            else:
                continue
        if pq.categories and p.category in pq.categories:
            score += 3.0

        haystack = kb.fold_vietnamese(f"{p.brand} {p.name} {localized_name(p, 'en')} {p.id}")
        if pq.raw_terms:
            term_hits = sum(1 for t in pq.raw_terms if t in haystack)
            score += term_hits * 2.5

        if pq.actives:
            a = _analyze_cached(p)
            act_hits = sum(1 for c in pq.actives if c in a.active_classes)
            score += act_hits * 3.0

        if score >= (6.0 if pq.brands else 5.0):
            if p.ingredients:
                score += 0.5
            if p.verified:
                score += 0.3
            scored.append((score, p))

    scored.sort(key=lambda kv: (-kv[0], kv[1].price_vnd or 9_999_999))

    # If user named 2+ brands (e.g. CeraVe vs La Roche-Posay), ensure top product from EACH brand!
    if len(pq.brands) >= 2:
        picked: list[Product] = []
        for brand in pq.brands[:3]:
            for _, p in scored:
                if p.brand == brand and p not in picked:
                    picked.append(p)
                    break
        if picked:
            return picked

    # If comparing/combining multiple products without explicit brand names, keep distinct brands first.
    if not pq.brands and (pq.is_compare or pq.is_combine_check):
        picked: list[Product] = []
        seen_brands: set[str] = set()
        for _, p in scored:
            if p.brand not in seen_brands:
                seen_brands.add(p.brand)
                picked.append(p)
            if len(picked) >= 3:
                break
        if len(picked) >= 2:
            return picked

    return [p for _, p in scored[:4]]


def handle_product_query(
    message: str,
    session: Session | None,
    *,
    profile: Profile | None = None,
    user_id: int | None = None,
    has_barrier_damage: bool = False,
    has_fungal_acne: bool = False,
    lang: Lang = "vi",
    http_client: Any = None,
    pinned_product_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Main entry for Cách 1 (Search) + Cách 3 (Full-INCI Review / Compare) over live catalog DB.

    pinned_product_ids: products the person pointed at in the conversation ('cái thứ 2', 'hai cái
    đầu'); they are reviewed directly instead of being searched for."""
    all_products = _load_all_products(session, user_id=user_id)
    if not all_products:
        return {"mode": "handoff", "products": [], "grounded_facts": "", "fallback_reply": ""}

    catalog_count = len(all_products)
    catalog_brands = sorted({p.brand for p in all_products})
    pq = parse_product_query(message, catalog_brands, profile=profile)
    avoid = Avoid.of(profile) if profile else Avoid()

    # Pure "chấm điểm routine có sẵn" or catalog-overview query with NO category/brand/active/price/product-name filter
    has_specific_query = len(pq.raw_terms) >= 2 and (pq.is_audit_or_review or pq.is_compare or pq.is_combine_check)
    if not (
        pq.categories
        or pq.brands
        or pq.actives
        or pq.inci_terms
        or pq.max_price
        or pq.min_price
        or pq.exclude_flags
        or pq.wants_mask
        or pq.wants_patch
        or pq.wants_lip
        or pq.wants_lash
        or has_specific_query
    ):
        folded_msg = kb.fold_vietnamese(message)
        is_catalog_overview = bool(
            re.search(
                r"\b(?:kho san pham|trong kho|kho hang|catalog|cua chung ta|co nhung gi|co gi|co bao nhieu|nhung nhom nao|nhung loai nao|gom nhung)\b",
                folded_msg,
            )
        )
        if is_catalog_overview:
            from collections import Counter

            cat_counts = Counter(p.category for p in all_products)
            cat_lines = [
                f"- **{_lbl(L.CATEGORY, cat, cat.value, lang)}**: {cnt} {'sản phẩm' if lang == 'vi' else 'products'}"
                for cat, cnt in cat_counts.most_common()
            ]
            prices = [p.price_vnd for p in all_products if p.price_vnd and p.price_vnd > 0]
            min_p = _format_vnd(min(prices)) if prices else "N/A"
            max_p = _format_vnd(max(prices)) if prices else "N/A"
            top_brands = ", ".join(b for b, _ in Counter(p.brand for p in all_products).most_common(8))
            reply_vi = (
                f"Kho dữ liệu hiện có **{catalog_count} sản phẩm Full INCI** từ **{len(catalog_brands)} thương hiệu** "
                f"(giá từ **{min_p} – {max_p}**), chia theo các nhóm chính:\n\n"
                + "\n".join(cat_lines)
                + f"\n\nMột số hãng tiêu biểu: *{top_brands}*...\n"
                "Bạn muốn mình lọc theo **nhóm sản phẩm**, **hoạt chất**, **ngân sách** hay **chấm hợp da theo Skin Quiz** nào?"
            )
            reply_en = (
                f"Our live catalog currently holds **{catalog_count} Full-INCI products** across **{len(catalog_brands)} brands** "
                f"(priced **{min_p} – {max_p}**), organized into:\n\n"
                + "\n".join(cat_lines)
                + f"\n\nPopular brands include *{top_brands}*...\n"
                "Tell me a **category**, **active**, or **budget** to filter products tailored to your Skin Quiz!"
            )
            return {
                "mode": "catalog_overview",
                "products": [],
                "grounded_facts": "\n".join(cat_lines),
                "fallback_reply": reply_vi if lang == "vi" else reply_en,
            }

        return {
            "mode": "handoff",
            "products": [],
            "grounded_facts": "",
            "fallback_reply": T(
                "Để **chấm điểm toàn bộ routine đang có** và quét xung đột từng chai một, bạn mở thẳng **Routine builder** nhé!\n\n"
                f"Ngoài ra, bạn cũng có thể nhắn ngay tại đây để mình tra cứu trong kho **{catalog_count} sản phẩm** — ví dụ:\n"
                "- *\"Gợi ý sữa rửa mặt cho da dầu không hương liệu dưới 300k\"*\n"
                "- *\"Review bảng thành phần Paula's Choice BHA 2%\"*\n"
                "- *\"So sánh kem chống nắng Anessa với La Roche-Posay\"*",
                "To score your full existing routine bottle-by-bottle, head straight to the **Routine builder**!\n\n"
                f"You can also ask me right here to search or audit our **{catalog_count}-product catalog**, e.g. *\"Gentle fragrance-free cleanser under 300k\"* or *\"Compare Anessa vs La Roche-Posay sunscreen\"*.",
            ),
        }

    # --- MODE A-0: ML Content-Based Dupe Finder (Position-Weighted INCI TF-IDF + Cosine Similarity) ---
    if pq.is_dupe and (pq.brands or len(pq.raw_terms) >= 1):
        ref_matches = _match_specific_products(all_products, pq)
        if ref_matches:
            target = ref_matches[0]
            analyzed_all_dupe: list[tuple[Product, ProductAnalysis]] = [(p, _analyze_cached(p)) for p in all_products]
            dupe_idx = get_dupe_index(analyzed_all_dupe)
            dupes = dupe_idx.find_dupes(
                target,
                max_price=pq.max_price,
                cheaper_only=pq.cheaper_only,
                exclude_flags=pq.exclude_flags,
                avoid=avoid,
                has_barrier_damage=has_barrier_damage,
                has_fungal_acne=has_fungal_acne,
                top_k=4,
            )
            if not dupes and pq.cheaper_only:
                dupes = dupe_idx.find_dupes(
                    target,
                    max_price=pq.max_price,
                    cheaper_only=False,
                    exclude_flags=pq.exclude_flags,
                    avoid=avoid,
                    has_barrier_damage=has_barrier_damage,
                    has_fungal_acne=has_fungal_acne,
                    top_k=4,
                )
            if dupes:
                ref_label = f"{target.brand} {localized_name(target, lang)}"
                cards_d: list[dict[str, Any]] = []
                fact_lines_d: list[str] = []
                for dm in dupes:
                    fit, reasons, warns = _score_product_fit(
                        dm.product,
                        dm.analysis,
                        profile,
                        skin_type=pq.skin_type,
                        avoid=avoid,
                        max_price=pq.max_price,
                        preferred_actives=list(_analyze_cached(target).active_classes),
                        exclude_flags=pq.exclude_flags,
                        gentle_preferred=pq.gentle_preferred,
                        has_barrier_damage=has_barrier_damage,
                        has_fungal_acne=has_fungal_acne,
                        lang=lang,
                    )
                    card = to_product_card_dict(
                        dm.product,
                        dm.analysis,
                        fit_score=fit,
                        fit_reasons=reasons,
                        allergen_warnings=warns,
                        lang=lang,
                        dupe_similarity=dm.similarity_pct,
                        dupe_of=ref_label,
                        shared_ingredients=dm.shared_ingredients,
                        price_savings_vnd=dm.price_savings_vnd,
                    )
                    cards_d.append(card)
                    save_txt = (
                        f" | tiết kiệm {_format_vnd(dm.price_savings_vnd)}"
                        if dm.price_savings_vnd and lang == "vi"
                        else (f" | save {_format_vnd(dm.price_savings_vnd)}" if dm.price_savings_vnd else "")
                    )
                    shared_txt = ", ".join(dm.shared_ingredients[:3]) or ("Cùng nhóm hoạt chất" if lang == "vi" else "Same active class")
                    fact_lines_d.append(
                        f"- **{dm.product.brand} — {card['name']}** ({_format_vnd(dm.product.price_vnd)}{save_txt} | "
                        f"Độ tương đồng ML INCI: **{dm.similarity_pct}%** | Hợp da: **{fit}%** | Chung INCI: {shared_txt})"
                    )
                header_d = (
                    f"Mình đã chạy thuật toán **ML Dupe Finder (TF-IDF Cosine Similarity trên Full INCI)** cho **{ref_label}** ({_format_vnd(target.price_vnd)}) và tìm thấy **{len(cards_d)} bản thay thế tương đồng nhất**:"
                    if lang == "vi"
                    else f"Ran **ML Dupe Finder (Position-Weighted INCI TF-IDF Cosine Similarity)** for **{ref_label}** ({_format_vnd(target.price_vnd)}) and found **{len(cards_d)} closest alternatives**:"
                )
                return {
                    "mode": "ml_dupe_finder",
                    "products": cards_d,
                    "grounded_facts": f"Reference product: {ref_label} ({_format_vnd(target.price_vnd)})\n" + "\n".join(fact_lines_d),
                    "fallback_reply": f"{header_d}\n\n" + "\n".join(fact_lines_d),
                }

    # --- MODE A: Specific Product Full-INCI Audit / Head-to-Head Comparison (Cách 3) ---
    by_id = {p.id: p for p in all_products}
    pinned = [by_id[pid] for pid in (pinned_product_ids or []) if pid in by_id]
    is_filtered_catalog_search = not pq.brands and (pq.max_price is not None or bool(pq.exclude_flags))
    if pinned or (
        not is_filtered_catalog_search
        and (pq.brands or len(pq.raw_terms) >= 2)
        and (pq.is_audit_or_review or pq.is_compare or pq.is_combine_check)
    ):
        matched = pinned or _match_specific_products(all_products, pq)
        if matched:
            cards: list[dict[str, Any]] = []
            fact_lines: list[str] = []
            all_analyses: list[tuple[Product, ProductAnalysis]] = []

            for p in matched[:3]:
                a = _analyze_cached(p)
                all_analyses.append((p, a))
                fit, reasons, warns = _score_product_fit(
                    p,
                    a,
                    profile,
                    skin_type=pq.skin_type,
                    avoid=avoid,
                    max_price=pq.max_price,
                    preferred_actives=pq.actives,
                    exclude_flags=pq.exclude_flags,
                    gentle_preferred=pq.gentle_preferred,
                    has_barrier_damage=has_barrier_damage,
                    has_fungal_acne=has_fungal_acne,
                    lang=lang,
                )
                card = to_product_card_dict(p, a, fit_score=fit, fit_reasons=reasons, allergen_warnings=warns, lang=lang)
                cards.append(card)

                acts_txt = ", ".join(card["active_classes"]) or ("Không có treatment mạnh (nền dịu nhẹ)" if lang == "vi" else "Gentle / no strong actives")
                flags_txt = ", ".join(card["flag_labels"]) or ("Không có cờ kích ứng nổi bật" if lang == "vi" else "No major irritant flags")
                warn_txt = f" | CẢNH BÁO HỒ SƠ: {'; '.join(warns)}" if warns else ""
                fact_lines.append(
                    f"- **{p.brand} — {card['name']}** ({card['category_label']}, {_format_vnd(p.price_vnd)}, {card['size'] or 'N/A'}, kết cấu: {p.texture.value if p.texture else 'N/A'}, quét {len(p.ingredients)} chất INCI, điểm hợp da: {fit}/100):\n"
                    f"  • Hoạt chất phát hiện: {acts_txt}\n"
                    f"  • Cờ kích ứng INCI: {flags_txt} (tải kích ứng: {a.irritation_load():.1f}){warn_txt}\n"
                    f"  • Nhận xét hợp da: {'; '.join(reasons)}"
                )

            # Check inter-product active conflicts when >= 2 products are being compared/combined
            conflict_notes: list[str] = []
            if len(all_analyses) >= 2:
                for i in range(len(all_analyses)):
                    for j in range(i + 1, len(all_analyses)):
                        pa, aa = all_analyses[i]
                        pb, ab = all_analyses[j]
                        for ca in aa.active_classes:
                            for cb in ab.active_classes:
                                pair = frozenset({ca, cb})
                                if pair in ACTIVE_CONFLICT_PAIRS:
                                    note_vi, note_en = ACTIVE_CONFLICT_PAIRS[pair]
                                    note = f"{pa.brand} ({_lbl(L.ACTIVE, ca, ca.value, lang)}) + {pb.brand} ({_lbl(L.ACTIVE, cb, cb.value, lang)}): {note_vi if lang == 'vi' else note_en}"
                                    if note not in conflict_notes:
                                        conflict_notes.append(note)

            if conflict_notes:
                fact_lines.append(
                    ("\n**Lưu ý khi dùng chung giữa các sản phẩm trên:**\n" if lang == "vi" else "\n**Combining notes:**\n")
                    + "\n".join(f"- {c}" for c in conflict_notes)
                )

            header = (
                f"Mình đã quét **Full INCI** trực tiếp từ kho sản phẩm cho **{len(cards)} sản phẩm** khớp nhất"
                if lang == "vi"
                else f"Audited **Full INCI** from our live catalog for **{len(cards)} matching product(s)**"
            )
            if profile:
                header += (
                    f" (đối chiếu với hồ sơ da `{profile.skin_type.value}` / nhạy cảm `{profile.sensitivity.value}`):"
                    if lang == "vi"
                    else f" (matched against your `{profile.skin_type.value}` / `{profile.sensitivity.value}` profile):"
                )
            else:
                header += ":"

            fallback_reply = f"{header}\n\n" + "\n".join(fact_lines)
            return {
                "mode": "product_audit",
                "products": cards,
                "grounded_facts": "\n".join(fact_lines),
                "fallback_reply": fallback_reply,
            }

    # --- MODE B: Live DB Product Search & Recommendation (Cách 1) ---
    analyzed_all: list[tuple[Product, ProductAnalysis]] = [(p, _analyze_cached(p)) for p in all_products]

    def _matches_inci_terms(p: Product, any_mode: bool) -> bool:
        if not pq.inci_terms:
            return True
        hay = " ".join(p.ingredients).lower() + " " + p.name.lower()
        hits = [any(k in hay for k in keys) for _, keys in pq.inci_terms]
        return any(hits) if (any_mode or len(hits) > 1 and pq.actives_any) else all(hits)

    def search_all(
        f: catalog.Filters,
        *,
        actives_any: bool = False,
        include_inci: bool = True,
    ) -> tuple[list[tuple[Product, ProductAnalysis]], int]:
        check_f = (
            catalog.Filters(
                categories=f.categories,
                brands=f.brands,
                skin_type=f.skin_type,
                actives=[] if actives_any else f.actives,
                exclude=f.exclude,
                min_price=f.min_price,
                max_price=f.max_price,
                avoid=f.avoid,
            )
            if actives_any
            else f
        )
        matched_pairs: list[tuple[Product, ProductAnalysis]] = []
        brand_set = set(check_f.brands)
        cat_set = set(check_f.categories)
        for p, a in analyzed_all:
            if cat_set and p.category not in cat_set:
                continue
            if brand_set and p.brand not in brand_set:
                continue
            if check_f.min_price is not None and (p.price_vnd is None or p.price_vnd < check_f.min_price):
                continue
            if check_f.max_price is not None and (p.price_vnd is None or p.price_vnd > check_f.max_price):
                continue
            if actives_any and f.actives and not (set(f.actives) & a.active_classes):
                continue
            if not catalog._matches(p, a, check_f):
                continue
            if include_inci and not _matches_inci_terms(p, any_mode=actives_any):
                continue
            matched_pairs.append((p, a))

        if pq.wants_lip:
            matched_pairs = [(p, a) for p, a in matched_pairs if is_lip_care(p)]
        elif pq.wants_lash:
            matched_pairs = [(p, a) for p, a in matched_pairs if is_lash_care(p)]
        elif pq.wants_patch:
            matched_pairs = [(p, a) for p, a in matched_pairs if is_patch(p) and not is_lip_care(p) and not is_lash_care(p)]
        else:
            matched_pairs = [
                (p, a) for p, a in matched_pairs
                if is_mask(p) == pq.wants_mask
                and not (pq.wants_mask and is_patch(p))
                and not is_lip_care(p)
                and not is_lash_care(p)
            ]
        if pq.wants_exfoliant and not pq.actives and not pq.wants_lip:
            exfoliants = [(p, a) for p, a in matched_pairs if is_exfoliant(p, a)]
            matched_pairs = exfoliants or matched_pairs
        if pq.textures:
            tex_hits = [(p, a) for p, a in matched_pairs if p.texture in pq.textures]
            matched_pairs = tex_hits or matched_pairs
        matched_pairs.sort(key=lambda pair: (kb.fold_vietnamese(pair[0].brand), kb.fold_vietnamese(pair[0].name)))
        return matched_pairs, len(matched_pairs)

    eff_exclude = list(pq.exclude_flags)
    if has_barrier_damage and "fragrance" not in eff_exclude:
        eff_exclude.append("fragrance")

    # Specific color/nickname product lookup ('Cậu biết chai Obagi vàng hong') -> don't hide the target bottle behind profile fragrance/budget filters
    folded_q_nick = kb.fold_vietnamese(message)
    has_color_nickname = bool(
        (any("obagi" in b.lower() for b in pq.brands) and re.search(r"\b(?:vang|xanh)\b", folded_q_nick))
        or (any("bioderma" in b.lower() for b in pq.brands) and re.search(r"\b(?:hong|xanh)\b", folded_q_nick))
    )
    if has_color_nickname:
        if not re.search(r"\b(?:khong huong lieu|khong mui|fragrance[- ]?free)\b", folded_q_nick):
            eff_exclude = []
            pq.exclude_flags = []
        if not re.search(r"\b(?:duoi|under|tam|khoang)\s+\d", folded_q_nick):
            pq.max_price = None

    filters = catalog.Filters(
        categories=pq.categories,
        brands=pq.brands,
        skin_type=pq.skin_type,
        actives=pq.actives,
        exclude=eff_exclude,
        min_price=pq.min_price,
        max_price=pq.max_price,
        avoid=avoid,
    )
    candidates, total = search_all(filters, actives_any=pq.actives_any)

    # If user listed multiple actives/INCI terms without 'hoặc' and zero bottles contain ALL of them, retry with ANY.
    if not candidates and not pq.actives_any and (len(pq.actives) >= 2 or len(pq.inci_terms) >= 2):
        candidates, total = search_all(filters, actives_any=True)

    # If user asked for both an ActiveClass AND an extra INCI term (e.g. 'PDRN hoặc Bakuchiol'), allow matching either.
    if not candidates and pq.actives and pq.inci_terms and pq.actives_any:
        cand_act, _ = search_all(filters, actives_any=True, include_inci=False)
        f_inci_only = catalog.Filters(
            categories=pq.categories,
            brands=pq.brands,
            skin_type=pq.skin_type,
            actives=[],
            exclude=pq.exclude_flags,
            min_price=pq.min_price,
            max_price=pq.max_price,
            avoid=avoid,
        )
        cand_inci, _ = search_all(f_inci_only, actives_any=True, include_inci=True)
        seen_ids: set[str] = set()
        merged: list[tuple[Product, ProductAnalysis]] = []
        for p, a in [*cand_inci, *cand_act]:
            if p.id not in seen_ids:
                seen_ids.add(p.id)
                merged.append((p, a))
        candidates, total = merged, len(merged)

    # Graceful relaxation if strict filters returned 0 results
    relaxed_note = ""
    price_dropped = False
    if not candidates and pq.max_price and pq.skin_type:
        # A price limit is usually firmer than a skin type ('rẻ hơn nữa'): keep it, drop the skin type first.
        price_kept = catalog.Filters(
            categories=pq.categories,
            brands=pq.brands,
            actives=pq.actives,
            exclude=pq.exclude_flags,
            min_price=pq.min_price,
            max_price=pq.max_price,
            avoid=avoid,
        )
        candidates, total = search_all(price_kept, actives_any=True)
        if candidates:
            relaxed_note = (
                " *(Trong tầm giá này chưa có chai ghi rõ cho loại da của bạn, đây là các lựa chọn gần nhất.)*"
                if lang == "vi"
                else " *(Nothing in this price range is labelled for your skin type; these are the closest options.)*"
            )
    if not candidates and (pq.actives or pq.inci_terms or pq.skin_type or pq.max_price):
        relaxed = catalog.Filters(
            categories=pq.categories,
            brands=pq.brands,
            actives=pq.actives,
            exclude=pq.exclude_flags,
            avoid=avoid,
        )
        candidates, total = search_all(relaxed, actives_any=True)
        price_dropped = bool(candidates and pq.max_price)
        if not candidates and pq.actives and pq.inci_terms and pq.actives_any:
            c_act, _ = search_all(relaxed, actives_any=True, include_inci=False)
            c_inci, _ = search_all(
                catalog.Filters(categories=pq.categories, brands=pq.brands, exclude=pq.exclude_flags, avoid=avoid),
                actives_any=True,
                include_inci=True,
            )
            seen_rel: set[str] = set()
            candidates = []
            for pair in [*c_inci, *c_act]:
                if pair[0].id not in seen_rel:
                    seen_rel.add(pair[0].id)
                    candidates.append(pair)
            total = len(candidates)
        if price_dropped:
            relaxed_note = (
                f" *(Kho chưa có sản phẩm nào khớp với giá dưới {_format_vnd(pq.max_price)}; đây là các lựa chọn rẻ nhất gần mức đó.)*"
                if lang == "vi"
                else f" *(No product matches under {_format_vnd(pq.max_price)}; these are the cheapest options closest to it.)*"
            )
        elif candidates:
            relaxed_note = (
                " *(Mình đã nới nhẹ điều kiện giá/loại da để tìm các lựa chọn an toàn gần nhất còn khớp dị ứng của bạn.)*"
                if lang == "vi"
                else " *(Relaxed price/skin-type slightly while keeping your allergy filters intact.)*"
            )

    if not candidates and pq.brands and (pq.categories or pq.actives or pq.inci_terms):
        # Brand requested doesn't carry that category/active -> drop brand BEFORE dropping category/active!
        relaxed_no_brand = catalog.Filters(
            categories=pq.categories,
            skin_type=pq.skin_type,
            actives=pq.actives,
            exclude=pq.exclude_flags,
            max_price=pq.max_price,
            avoid=avoid,
        )
        candidates, total = search_all(relaxed_no_brand, actives_any=True)
        if not candidates:
            relaxed_no_brand_loose = catalog.Filters(
                categories=pq.categories,
                actives=pq.actives,
                exclude=pq.exclude_flags,
                avoid=avoid,
            )
            candidates, total = search_all(relaxed_no_brand_loose, actives_any=True)
        if candidates:
            brand_txt = ", ".join(pq.brands)
            relaxed_note = (
                f" *(Kho hiện chưa có đúng dòng sản phẩm bạn tìm của {brand_txt}, nên mình gợi ý các lựa chọn phù hợp nhất từ hãng khác còn khớp tiêu chí & dị ứng của bạn.)*"
                if lang == "vi"
                else f" *(Our catalog has no exact match for that category/active from {brand_txt}, so here are the best matching alternatives from other brands.)*"
            )

    if not candidates and pq.brands and not (pq.categories or pq.actives or pq.inci_terms):
        relaxed_b = catalog.Filters(brands=pq.brands, avoid=avoid)
        candidates, total = search_all(relaxed_b)

    if not candidates:
        return {
            "mode": "product_search_empty",
            "products": [],
            "grounded_facts": "",
            "fallback_reply": T(
                f"Hiện trong kho {catalog_count} sản phẩm chưa có chai nào khớp đồng thời tất cả tiêu chí lọc quá chặt trên. "
                "Bạn thử nới rộng mức giá, đổi thương hiệu hoặc mở trang **Sản phẩm** / **Routine builder** để duyệt thêm nhé!",
                "No product in our live catalog matched every strict filter at once. Try widening the price range or browsing the **Products** catalog!",
            ),
        }

    sem_scores = (
        get_product_semantic_ranker().score_candidates(message, candidates, analyzed_all, client=http_client)
        if len(candidates) > 1
        else {}
    )

    folded_msg_rank = kb.fold_vietnamese(message)
    wants_oil_balm_for_makeup = (
        Category.makeup_remover in pq.categories
        and not re.search(r"\b(?:micellar|nuoc tay trang|cleansing water)\b", folded_msg_rank)
        and (
            bool(re.search(r"\b(?:co make|make ?up|makeup|trang diem|chong troi|waterproof|khang nuoc|dam)\b", folded_msg_rank))
            or bool(profile is not None and profile.makeup in (Makeup.daily, Makeup.heavy))
        )
    )

    wants_enzyme_exfoliant = (
        ActiveClass.enzyme in pq.actives
        and not re.search(r"\b(?:cham mun|spot|acne gel)\b", folded_msg_rank)
    )

    ranked: list[tuple[int, int, int, dict[str, Any]]] = []
    for p, a in candidates:
        fit, reasons, warns = _score_product_fit(
            p,
            a,
            profile,
            skin_type=pq.skin_type,
            avoid=avoid,
            max_price=pq.max_price,
            preferred_actives=pq.actives,
            exclude_flags=pq.exclude_flags,
            gentle_preferred=pq.gentle_preferred,
            has_barrier_damage=has_barrier_damage,
            has_fungal_acne=has_fungal_acne,
            lang=lang,
        )
        if wants_oil_balm_for_makeup and p.category == Category.makeup_remover:
            p_name_f = kb.fold_vietnamese(p.name)
            is_oil_or_balm = (
                p.texture == Texture.oil
                or bool(re.search(r"\b(?:oil|balm|dau tay trang|sap tay trang|sherbet|melting|cleansing oil|cleansing balm)\b", p_name_f))
            )
            is_eye_only = bool(re.search(r"\b(?:mascara remover|eye.*lip|mat.*moi)\b", p_name_f))
            is_water_micellar = bool(re.search(r"\b(?:micellar|cleansing water|nuoc tay trang)\b", p_name_f))
            if is_oil_or_balm and not is_eye_only:
                fit = min(100, fit + 18)
                reasons.insert(
                    0,
                    (
                        "Dầu/sáp tẩy trang hòa tan tốt lớp makeup & KCN chống nước (nhớ nhũ hóa kỹ)"
                        if lang == "vi"
                        else "Cleansing oil/balm dissolves makeup & waterproof UV thoroughly (emulsify well)"
                    ),
                )
            elif is_eye_only:
                fit = max(20, fit - 28)
            elif is_water_micellar:
                fit = max(30, fit - 18)
        if wants_enzyme_exfoliant:
            p_name_f = kb.fold_vietnamese(p.name)
            is_enzyme_exf = bool(
                re.search(
                    r"\b(?:peeling|peel|enzyme|powder wash|powder cleanser|cleansing powder|washing powder|microfoliant|milkfoliant|rice polish)\b",
                    p_name_f,
                )
            )
            is_spot_prod = bool(re.search(r"\b(?:spot|cham mun)\b", p_name_f))
            if is_enzyme_exf and not is_spot_prod:
                fit = min(100, fit + 16)
                reasons.insert(
                    0,
                    (
                        "Tẩy tế bào chết / rửa mặt Enzyme sinh học chuyên biệt, dịu nhẹ không hạt vật lý"
                        if lang == "vi"
                        else "Dedicated enzymatic exfoliant / enzyme powder wash — gentle, non-abrasive"
                    ),
                )
            elif is_spot_prod:
                fit = max(25, fit - 20)
        if pq.inci_terms:
            hay_inci = " ".join(p.ingredients).lower() + " " + p.name.lower()
            matched_labels = [lbl for lbl, keys in pq.inci_terms if any(k in hay_inci for k in keys)]
            if matched_labels:
                fit = min(100, fit + 10)
                reasons.insert(
                    0,
                    (f"Chứa đúng thành phần cần tìm: {', '.join(matched_labels)}" if lang == "vi" else f"Contains target ingredient(s): {', '.join(matched_labels)}"),
                )
            if any(lbl == "Dầu thực vật" for lbl in matched_labels) and p.texture == Texture.oil:
                fit = min(100, fit + 8)
            if any(lbl == "Đất sét khoáng" for lbl in matched_labels) and any(w in kb.fold_vietnamese(p.name) for w in ("clay", "dat set", "volcanic", "kaolin")):
                fit = min(100, fit + 8)
    # Mild boost if extra name tokens match
        if pq.raw_terms:
            hay = kb.fold_vietnamese(f"{p.name} {p.brand}")
            fit = min(100, fit + min(6, sum(3 for t in pq.raw_terms if t in hay)))
        # Colloquial Vietnamese color/nickname boosts (e.g. 'Obagi vàng' -> Professional-C / Hạt Vàng)
        p_name_f2 = kb.fold_vietnamese(p.name)
        nickname_hit = 0
        if "obagi" in kb.fold_vietnamese(p.brand) and re.search(r"\bvang\b", folded_msg_rank):
            if "hat vang" in p_name_f2 or "hydro-drops" in p_name_f2:
                fit = min(100, fit + 35)
                nickname_hit = 2
                reasons.insert(
                    0,
                    "Đúng chai 'Obagi vàng' (Daily Hydro-Drops Serum Hạt Vàng)"
                    if lang == "vi"
                    else "Exact match for 'Obagi vàng' (Daily Hydro-Drops)",
                )
            elif any(k in p_name_f2 for k in ("professional-c", "professional c")):
                fit = min(100, fit + 20)
                nickname_hit = 1
        elif "obagi" in kb.fold_vietnamese(p.brand) and re.search(r"\bxanh\b", folded_msg_rank):
            if "clenziderm" in p_name_f2:
                fit = min(100, fit + 28)
                nickname_hit = 1
        elif "bioderma" in kb.fold_vietnamese(p.brand) and re.search(r"\bhong\b", folded_msg_rank):
            if "sensibio" in p_name_f2:
                fit = min(100, fit + 28)
                nickname_hit = 1
        elif "bioderma" in kb.fold_vietnamese(p.brand) and re.search(r"\bxanh\b", folded_msg_rank):
            if any(k in p_name_f2 for k in ("sebium", "hydrabio")):
                fit = min(100, fit + 28)
                nickname_hit = 1
        sem_boost = round(max(0.0, sem_scores.get(p.id, 0.0) - 0.30) * 28.0)
        card = to_product_card_dict(p, a, fit_score=fit, fit_reasons=reasons[:3], allergen_warnings=warns, lang=lang)
        ranked.append((nickname_hit, fit + sem_boost, fit, card))

    pick_one = bool(
        re.search(
            r"\b(?:(?:1|mot)\s+(?:san pham|chai|loai|tuyp|mon|cai|product)|hop nhat|phu hop nhat|tot nhat|duy nhat|chon\s+1|top\s*1|best one|pick one|single best)\b",
            kb.fold_vietnamese(message),
        )
    )
    max_cards = 1 if pick_one else 5

    ranked.sort(key=lambda kv: (-kv[0], -kv[1], -kv[2], kv[3]["price_vnd"] or 9_999_999))
    if price_dropped:
        # Nothing was within the price asked for: the closest prices answer it best.
        ranked.sort(key=lambda kv: kv[3]["price_vnd"] or 9_999_999)
    # Brand diversity: max 2 per brand when user didn't filter to a single brand
    top_cards: list[dict[str, Any]] = []
    brand_counts: dict[str, int] = {}
    for _, _, _, card in ranked:
        b = card["brand"]
        if not pq.brands and brand_counts.get(b, 0) >= 2:
            continue
        brand_counts[b] = brand_counts.get(b, 0) + 1
        top_cards.append(card)
        if len(top_cards) >= max_cards:
            break

    def _inci_status_txt(card: dict[str, Any]) -> str:
        flags = card.get("irritant_flags") or []
        if flags:
            return (f"Cảnh báo INCI: {', '.join(flags)}" if lang == "vi" else f"INCI flags: {', '.join(flags)}")
        return ("INCI sạch (không hương liệu/cồn khô/SLS)" if lang == "vi" else "Clean INCI (no fragrance/drying alcohol/SLS)")

    lines = [
        f"- **{c['brand']} — {c['name']}** ({_format_vnd(c['price_vnd'])}, điểm hợp: {c['fit_score']}/100): {'; '.join(c['fit_reasons'])} | {_inci_status_txt(c)}"
        for c in top_cards
    ]
    filter_bits: list[str] = []
    if pq.categories:
        filter_bits.append(", ".join(_lbl(L.CATEGORY, c, c.value, lang) for c in pq.categories))
    if pq.brands:
        filter_bits.append(", ".join(pq.brands))
    if pq.actives:
        filter_bits.append(", ".join(_lbl(L.ACTIVE, a, a.value, lang) for a in pq.actives))
    if pq.inci_terms:
        filter_bits.append(", ".join(lbl for lbl, _ in pq.inci_terms))
    if pq.skin_type is not None:
        filter_bits.append(_lbl(L.SKIN_TYPE, pq.skin_type, pq.skin_type.value, lang))
    if pq.max_price:
        filter_bits.append(f"≤ {_format_vnd(pq.max_price)}")
    if "fragrance" in pq.exclude_flags:
        filter_bits.append("không hương liệu" if lang == "vi" else "fragrance-free")

    criteria_txt = " • ".join(filter_bits) if filter_bits else ("hồ sơ da của bạn" if lang == "vi" else "your skin profile")
    profile_source_note = (
        " (đã tự động lọc theo **Hồ sơ Skin Quiz** của bạn)"
        if (profile is not None and lang == "vi")
        else (" (automatically matched to your **Skin Quiz profile**)" if profile is not None else "")
    )
    if pick_one and top_cards:
        fallback_reply = (
            f"Dựa trên tiêu chí ({criteria_txt}){profile_source_note}, đây là **1 lựa chọn phù hợp nhất** trong {total} sản phẩm khớp kho dữ liệu:{relaxed_note}\n\n"
            + "\n".join(lines)
            if lang == "vi"
            else f"Based on ({criteria_txt}){profile_source_note}, here is the **#1 best match** out of {total} catalog products:{relaxed_note}\n\n"
            + "\n".join(lines)
        )
    elif price_dropped:
        fallback_reply = (
            f"Kho chưa có sản phẩm nào khớp tiêu chí ({criteria_txt}). Dưới đây là **{len(top_cards)} lựa chọn rẻ nhất** gần mức giá đó:\n\n"
            + "\n".join(lines)
            if lang == "vi"
            else f"No catalog product matches ({criteria_txt}). Here are the **{len(top_cards)} cheapest options** closest to that price:\n\n"
            + "\n".join(lines)
        )
    else:
        fallback_reply = (
            f"Mình tìm thấy **{total} sản phẩm** khớp tiêu chí ({criteria_txt}){profile_source_note} — dưới đây là **{len(top_cards)} lựa chọn nổi bật nhất** đã quét Full INCI & lọc dị ứng:{relaxed_note}\n\n"
            + "\n".join(lines)
            if lang == "vi"
            else f"Found **{total} matching product(s)** ({criteria_txt}){profile_source_note} — here are the top **{len(top_cards)} INCI-verified picks**:{relaxed_note}\n\n"
            + "\n".join(lines)
        )
    return {
        "mode": "product_search",
        "products": top_cards,
        "grounded_facts": "\n".join(lines),
        "fallback_reply": fallback_reply,
    }


# ---------------------------------------------------------------------------
# Feature 2: Attach Real Verified Products to Each CP-SAT Routine Step (Cách 2)
# ---------------------------------------------------------------------------


def _map_solver_skin(s: str) -> SkinType:
    if s == "oily":
        return SkinType.oily
    if s == "dry":
        return SkinType.dry
    return SkinType.combination


def _map_solver_sens(s: str) -> Sensitivity:
    if s == "high":
        return Sensitivity.high
    if s == "med":
        return Sensitivity.medium
    return Sensitivity.low


def attach_products_to_routine_card(
    sessions: dict[str, list[dict[str, Any]]],
    db_session: Session,
    *,
    profile: Profile | None = None,
    solver_skin_type: str = "combo_oily",
    solver_sensitivity: str = "med",
    budget_vnd: int | None = None,
    has_barrier_damage: bool = False,
    has_fungal_acne: bool = False,
    lang: Lang = "vi",
) -> tuple[dict[str, list[dict[str, Any]]], int]:
    """Attach 1–2 real verified catalog products to each routine step and compute estimated total VND."""
    all_products = _load_all_products(db_session)
    if not all_products:
        return sessions, 0

    skin_type = profile.skin_type if profile else _map_solver_skin(solver_skin_type)
    sensitivity = profile.sensitivity if profile else _map_solver_sens(solver_sensitivity)
    avoid = Avoid.of(profile) if profile else Avoid()
    exclude_flags = ["fragrance"] if ((profile and profile.avoid_fragrance) or has_barrier_damage or sensitivity == Sensitivity.high) else []

    # Pre-analyze catalog once for fast multi-step matching
    analyzed_by_cat: dict[Category, list[tuple[Product, ProductAnalysis]]] = {}
    clay_masks: list[tuple[Product, ProductAnalysis]] = []
    for p in all_products:
        if is_lip_care(p) or is_lash_care(p):
            continue
        a = _analyze_cached(p)
        if is_mask(p):
            if any(k in kb.fold_vietnamese(p.name) for k in ("dat set", "clay", "kaolin", "bentonite")) and not is_patch(p):
                clay_masks.append((p, a))
            continue
        analyzed_by_cat.setdefault(p.category, []).append((p, a))

    # Count distinct product slots to compute reasonable per-step budget guideline
    unique_slots: set[tuple[str, int | None]] = set()
    for steps in sessions.values():
        for st in steps:
            if st["lt"] in LT_TO_CATEGORY:
                unique_slots.add((st["lt"], st.get("active_id")))
    per_step_budget = int((budget_vnd / max(1, len(unique_slots))) * 1.35) if budget_vnd and budget_vnd > 0 else None

    slot_cache: dict[tuple[str, int | None], list[dict[str, Any]]] = {}

    def pick_for_step(lt: str, active_id: int | None) -> list[dict[str, Any]]:
        key = (lt, active_id)
        if key in slot_cache:
            return slot_cache[key]
        cat = LT_TO_CATEGORY.get(lt)
        if cat is None:
            slot_cache[key] = []
            return []

        target_cls = SOLVER_ID_TO_ACTIVE_CLASS.get(active_id) if active_id is not None else None
        if lt == "LT16" and clay_masks:
            pool = list(clay_masks)
        else:
            pool = list(analyzed_by_cat.get(cat, []))
        # For treatment/serum steps with a specific active, search both serum and treatment categories
        if cat in (Category.serum, Category.treatment) and target_cls is not None:
            other = Category.treatment if cat == Category.serum else Category.serum
            pool.extend(analyzed_by_cat.get(other, []))

        # Hard-filter user allergies first
        safe_pool = [(p, a) for p, a in pool if not (avoid and allergens.find(p, avoid))]
        if not safe_pool:
            safe_pool = pool

        # If targeting a specific active class, filter to products containing it (fallback to full pool if none)
        if target_cls is not None:
            with_active = [(p, a) for p, a in safe_pool if target_cls in a.active_classes]
            if with_active:
                safe_pool = with_active

        scored: list[tuple[int, dict[str, Any]]] = []
        for p, a in safe_pool:
            fit, reasons, warns = _score_product_fit(
                p,
                a,
                profile,
                skin_type=skin_type,
                sensitivity=sensitivity,
                avoid=avoid,
                max_price=per_step_budget,
                preferred_actives=[target_cls] if target_cls else None,
                exclude_flags=exclude_flags,
                gentle_preferred=sensitivity in (Sensitivity.medium, Sensitivity.high) or has_barrier_damage,
                has_barrier_damage=has_barrier_damage,
                has_fungal_acne=has_fungal_acne,
                lang=lang,
            )
            scored.append(
                (
                    fit,
                    to_product_card_dict(
                        p,
                        a,
                        fit_score=fit,
                        fit_reasons=reasons,
                        allergen_warnings=warns,
                        lang=lang,
                        step_lt=lt,
                    ),
                )
            )

        scored.sort(key=lambda kv: (-kv[0], kv[1]["price_vnd"] or 9_999_999))
        picks: list[dict[str, Any]] = []
        seen_brands: set[str] = set()
        for _, card in scored:
            if card["brand"] in seen_brands and len(scored) > 2:
                continue
            seen_brands.add(card["brand"])
            picks.append(card)
            if len(picks) >= 2:
                break
        slot_cache[key] = picks
        return picks

    # Attach to every session step and sum unique top-1 picks for estimated routine cost
    seen_top_ids: set[str] = set()
    est_total = 0
    for steps in sessions.values():
        for st in steps:
            picks = pick_for_step(st["lt"], st.get("active_id"))
            st["suggested_products"] = picks
            if picks:
                top_id = picks[0]["id"]
                if top_id not in seen_top_ids:
                    seen_top_ids.add(top_id)
                    if picks[0]["price_vnd"]:
                        est_total += int(picks[0]["price_vnd"])

    return sessions, est_total
