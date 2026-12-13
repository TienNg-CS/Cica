"""Machine Learning Content-Based INCI Dupe Finder (Position-Weighted TF-IDF + Cosine Similarity).

Models each product in the 978-SKU catalog as a normalized feature vector combining:
  1. Position-weighted Full INCI TF-IDF features (earlier INCI items get higher logarithmic weight,
     ubiquitous solvents like Water/Aqua are naturally down-weighted by Inverse Document Frequency).
  2. Active-Class functional features (boosted weight so dupes preserve the core clinical mechanism).

Computes Cosine Similarity between a reference product and all compatible-category candidates to
recommend verified cheaper/gentler dupes with transparent shared-INCI explanations and VND savings.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable

import numpy as np

from ..models import Category, Product
from ..scoring import allergens
from ..scoring.allergens import Avoid
from ..scoring.analysis import ProductAnalysis

DUPE_QUERY_CUES: tuple[str, ...] = (
    "dupe",
    "ban dupe",
    "giong ",
    "tuong tu",
    "tuong duong",
    "thay the cho",
    "thay cho",
    "ban re hon",
    "na na",
    "similar to",
    "alternative to",
    "cheaper version",
    "dupe for",
    "dupe of",
)

# Compatible category groups so e.g. a BHA liquid toner/treatment can match exfoliant serums/treatments
_COMPATIBLE_CATEGORIES: dict[Category, set[Category]] = {
    Category.serum: {Category.serum, Category.treatment, Category.essence},
    Category.treatment: {Category.treatment, Category.serum, Category.toner},
    Category.toner: {Category.toner, Category.essence, Category.treatment},
    Category.essence: {Category.essence, Category.toner, Category.serum},
    Category.moisturizer: {Category.moisturizer},
    Category.cleanser: {Category.cleanser},
    Category.sunscreen: {Category.sunscreen},
    Category.makeup_remover: {Category.makeup_remover},
    Category.eye_cream: {Category.eye_cream},
}

_BORING_INCI = frozenset(
    {
        "water", "aqua", "eau", "water/aqua/eau", "aqua/water", "aqua/water/eau",
        "phenoxyethanol", "ethylhexylglycerin", "disodium edta", "tetrasodium edta",
        "sodium hydroxide", "citric acid", "chlorphenesin", "1,2-hexanediol",
    }
)

# Functional INCI derivative families injected into the TruncatedSVD latent formulation space
# so two formulas using different salt/ester forms (e.g. Sodium Hyaluronate vs Hydrolyzed HA,
# or Ascorbyl Glucoside vs 3-O-Ethyl Ascorbic Acid) map close together in latent space.
_INCI_FUNCTIONAL_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("func:hyaluronic", ("hyaluronic acid", "sodium hyaluronate", "hydrolyzed hyaluronic", "hyaluronate crosspolymer", "polyglutamic")),
    ("func:vitc", ("ascorbic acid", "ascorbyl glucoside", "ethyl ascorbic", "sodium ascorbyl phosphate", "magnesium ascorbyl phosphate", "tetrahexyldecyl ascorbate", "ascorbyl tetraisopalmitate")),
    ("func:retinoid", ("retinol", "retinal", "retinaldehyde", "hydroxypinacolone retinoate", "retinyl palmitate", "bakuchiol")),
    ("func:salicylate", ("salicylic acid", "betaine salicylate", "capryloyl salicylic acid", "willow bark")),
    ("func:aha", ("glycolic acid", "lactic acid", "mandelic acid", "malic acid", "tartaric acid")),
    ("func:pha", ("gluconolactone", "lactobionic acid")),
    ("func:ceramide", ("ceramide np", "ceramide ap", "ceramide eop", "ceramide ns", "ceramide ng", "phytosphingosine", "cholesterol")),
    ("func:cica", ("centella asiatica", "madecassoside", "asiaticoside", "madecassic acid", "asiatic acid")),
    ("func:b5", ("panthenol", "dexpanthenol", "calcium pantothenate")),
    ("func:niacinamide", ("niacinamide", "acetyl glucosamine")),
    ("func:vit_e_antiox", ("tocopherol", "tocopheryl acetate", "ferulic acid", "ubiquinone", "idebenone", "astaxanthin", "resveratrol", "glutathione")),
    ("func:pigment", ("tranexamic acid", "alpha-arbutin", "arbutin", "kojic", "phenylethyl resorcinol", "hexylresorcinol", "butylresorcinol", "isobutylamido thiazolyl resorcinol", "mercaptonicotinoyl glycine")),
    ("func:peptide", ("tripeptide", "tetrapeptide", "hexapeptide", "pentapeptide", "oligopeptide", "polypeptide", "sh-oligopeptide")),
    ("func:squalane_emollient", ("squalane", "caprylic/capric triglyceride", "shea butter", "butyrospermum parkii", "ectoin", "beta-glucan")),
    ("func:zinc_acne", ("zinc pca", "zinc oxide", "zinc gluconate", "sulfur", "benzoyl peroxide", "o-cymen-5-ol")),
    ("func:clay", ("kaolin", "bentonite", "montmorillonite", "illite")),
    ("func:ferment", ("bifida ferment", "galactomyces ferment", "lactobacillus ferment", "saccharomyces ferment")),
    ("func:uv_modern", ("bis-ethylhexyloxyphenol", "diethylamino hydroxybenzoyl", "ethylhexyl triazone", "methylene bis-benzotriazolyl", "terephthalylidene dicamphor", "titanium dioxide", "zinc oxide")),
)


def _functional_tags(normed_inci: list[str]) -> list[str]:
    joined = " | ".join(normed_inci)
    return [fname for fname, cues in _INCI_FUNCTIONAL_FAMILIES if any(c in joined for c in cues)]


def _norm_inci(raw: str) -> str:
    cleaned = re.sub(r"\s*\([^)]*\)", "", raw).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def is_dupe_query(folded: str) -> bool:
    return any(cue in folded for cue in DUPE_QUERY_CUES)


@dataclass(frozen=True)
class DupeMatch:
    product: Product
    analysis: ProductAnalysis
    similarity_pct: int
    inci_cosine: float
    active_cosine: float
    shared_ingredients: list[str]
    price_savings_vnd: int | None
    latent_cosine: float = 0.0


def _analysis_has_flag(analysis: ProductAnalysis, flag: str) -> bool:
    """Safely check irritant/comedogenic exclusion flags on ProductAnalysis."""
    f = (flag or "").strip().lower()
    if f in {"fragrance", "parfum"}:
        return bool(analysis.fragrance or analysis.fragrance_allergens)
    if f in {"alcohol", "drying_alcohol"}:
        return bool(analysis.drying_alcohol)
    if f in {"essential_oil", "essential_oils"}:
        return bool(analysis.essential_oils)
    if f in {"sls", "harsh_surfactant", "harsh_surfactants"}:
        return bool(analysis.harsh_surfactants)
    if f == "comedogenic":
        return bool(analysis.comedogenic)
    return bool(getattr(analysis, f, False))


class InciDupeIndex:
    """Cached TF-IDF + TruncatedSVD Latent Formulation + Active-Class vector space over the catalog."""

    def __init__(self, items: list[tuple[Product, ProductAnalysis]], *, svd_dim: int = 48) -> None:
        self.items = items
        self.n = max(1, len(items))
        self.svd_dim = svd_dim
        self.idf: dict[str, float] = {}
        self.inci_vecs: dict[str, dict[str, float]] = {}
        self.inci_norms: dict[str, float] = {}
        self.latent_vecs: dict[str, np.ndarray] = {}
        self.active_sets: dict[str, set[str]] = {}
        self.display_names: dict[str, str] = {}
        self._fit()

    def _fit(self) -> None:
        df: Counter[str] = Counter()
        per_prod_inci: dict[str, list[str]] = {}
        per_prod_funcs: dict[str, list[str]] = {}

        for p, a in self.items:
            seen: set[str] = set()
            normed_list: list[str] = []
            for raw in p.ingredients:
                tok = _norm_inci(raw)
                if not tok or len(tok) < 3:
                    continue
                if tok not in self.display_names:
                    self.display_names[tok] = raw.strip()
                normed_list.append(tok)
                if tok not in seen:
                    seen.add(tok)
                    df[tok] += 1
            funcs = _functional_tags(normed_list)
            for fn in funcs:
                if fn not in seen:
                    seen.add(fn)
                    df[fn] += 1
            per_prod_inci[p.id] = normed_list
            per_prod_funcs[p.id] = funcs
            self.active_sets[p.id] = {c.value for c in a.active_classes}

        self.idf = {
            tok: math.log((self.n + 1.0) / (freq + 1.0)) + 1.0
            for tok, freq in df.items()
        }

        # Build exact position-weighted INCI vectors + compact vocabulary for TruncatedSVD
        svd_terms = [tok for tok, freq in df.items() if freq >= 2 or tok.startswith("func:")]
        term_to_col = {tok: i for i, tok in enumerate(svd_terms)}
        mat = np.zeros((len(self.items), max(1, len(svd_terms))), dtype=np.float32)

        for row_idx, (p, _) in enumerate(self.items):
            vec: dict[str, float] = {}
            for pos, tok in enumerate(per_prod_inci[p.id]):
                # Position weighting: earlier ingredients in INCI carry higher concentration
                pos_w = 1.0 / math.log2(pos + 2.0)
                w = pos_w * self.idf.get(tok, 1.0)
                if tok not in vec or w > vec[tok]:
                    vec[tok] = w
            norm = math.sqrt(sum(v * v for v in vec.values()))
            self.inci_vecs[p.id] = vec
            self.inci_norms[p.id] = norm

            if svd_terms:
                for tok, w in vec.items():
                    col = term_to_col.get(tok)
                    if col is not None:
                        mat[row_idx, col] = w
                for fn in per_prod_funcs[p.id]:
                    col = term_to_col.get(fn)
                    if col is not None:
                        mat[row_idx, col] = 1.35 * self.idf.get(fn, 1.0)
                r_norm = float(np.linalg.norm(mat[row_idx]))
                if r_norm > 0.0:
                    mat[row_idx] /= r_norm

        # Exact TruncatedSVD latent formulation space (LSA) for cross-derivative dupe matching
        if len(self.items) >= 4 and len(svd_terms) >= 4:
            k = min(self.svd_dim, len(self.items) - 1, len(svd_terms) - 1)
            try:
                u, s, _ = np.linalg.svd(mat, full_matrices=False)
                latent = u[:, :k] * s[:k]
                norms = np.linalg.norm(latent, axis=1, keepdims=True)
                norms = np.where(norms > 0.0, norms, 1.0)
                latent = (latent / norms).astype(np.float32)
                for row_idx, (p, _) in enumerate(self.items):
                    self.latent_vecs[p.id] = latent[row_idx]
            except Exception:
                self.latent_vecs = {}

    def _latent_cosine(self, id_a: str, id_b: str) -> float:
        va = self.latent_vecs.get(id_a)
        vb = self.latent_vecs.get(id_b)
        if va is None or vb is None:
            return 0.0
        return max(0.0, float(np.dot(va, vb)))

    def _cosine(self, id_a: str, id_b: str) -> float:
        na = self.inci_norms.get(id_a, 0.0)
        nb = self.inci_norms.get(id_b, 0.0)
        if na == 0.0 or nb == 0.0:
            return 0.0
        va = self.inci_vecs[id_a]
        vb = self.inci_vecs[id_b]
        if len(va) > len(vb):
            va, vb = vb, va
        dot = sum(val * vb[k] for k, val in va.items() if k in vb)
        return dot / (na * nb)

    def _active_similarity(self, id_a: str, id_b: str) -> float:
        sa = self.active_sets.get(id_a, set())
        sb = self.active_sets.get(id_b, set())
        if not sa and not sb:
            return 0.65  # both are gentle / non-active basics
        if not sa or not sb:
            return 0.0
        inter = len(sa & sb)
        return inter / math.sqrt(len(sa) * len(sb))

    def _shared_key_inci(self, id_a: str, id_b: str, limit: int = 4) -> list[str]:
        va = self.inci_vecs.get(id_a, {})
        vb = self.inci_vecs.get(id_b, {})
        common = [k for k in va if k in vb and k not in _BORING_INCI]
        common.sort(key=lambda k: self.idf.get(k, 1.0) * (va[k] + vb[k]), reverse=True)
        return [self.display_names.get(k, k) for k in common[:limit]]

    def find_dupes(
        self,
        target: Product,
        *,
        max_price: int | None = None,
        cheaper_only: bool = False,
        exclude_flags: Iterable[str] = (),
        avoid: Avoid | None = None,
        has_barrier_damage: bool = False,
        has_fungal_acne: bool = False,
        top_k: int = 4,
    ) -> list[DupeMatch]:
        compat_cats = _COMPATIBLE_CATEGORIES.get(target.category, {target.category})
        excl = set(exclude_flags)
        if has_barrier_damage:
            excl.add("fragrance")
        matches: list[DupeMatch] = []

        for cand, cand_analysis in self.items:
            if cand.id == target.id:
                continue
            if cand.category not in compat_cats:
                continue
            if excl and any(_analysis_has_flag(cand_analysis, f) for f in excl):
                continue
            if avoid and allergens.find(cand, avoid):
                continue
            if max_price is not None and (cand.price_vnd is None or cand.price_vnd > max_price):
                continue
            if cheaper_only and target.price_vnd is not None:
                if cand.price_vnd is None or cand.price_vnd >= target.price_vnd:
                    continue

            inci_cos = self._cosine(target.id, cand.id)
            latent_cos = self._latent_cosine(target.id, cand.id)
            act_cos = self._active_similarity(target.id, cand.id)
            # Blend exact INCI (42%) + TruncatedSVD latent formulation (23%) + functional active mechanism (35%)
            if self.latent_vecs:
                combined = 0.42 * inci_cos + 0.23 * latent_cos + 0.35 * act_cos
            else:
                combined = 0.62 * inci_cos + 0.38 * act_cos
            if cand.category == target.category:
                combined = min(0.99, combined + 0.04)
            if cand.texture and target.texture and cand.texture == target.texture:
                combined = min(0.99, combined + 0.03)
            if has_barrier_damage and cand_analysis.irritation_load() <= 1.0:
                combined = min(0.99, combined + 0.03)
            if has_fungal_acne and cand_analysis.comedogenic:
                combined = max(0.0, combined - 0.12)
            sim_pct = max(1, min(99, round(combined * 100)))

            if sim_pct < 25:
                continue

            savings: int | None = None
            if target.price_vnd and cand.price_vnd and target.price_vnd > cand.price_vnd:
                savings = target.price_vnd - cand.price_vnd

            matches.append(
                DupeMatch(
                    product=cand,
                    analysis=cand_analysis,
                    similarity_pct=sim_pct,
                    inci_cosine=round(inci_cos, 4),
                    active_cosine=round(act_cos, 4),
                    shared_ingredients=self._shared_key_inci(target.id, cand.id),
                    price_savings_vnd=savings,
                    latent_cosine=round(latent_cos, 4),
                )
            )

        matches.sort(
            key=lambda m: (
                -m.similarity_pct,
                -(m.price_savings_vnd or 0),
                m.product.price_vnd or 9_999_999,
            )
        )
        # Prefer brand diversity in top_k dupes
        picked: list[DupeMatch] = []
        seen_brands: set[str] = set()
        for m in matches:
            if m.product.brand in seen_brands and len(matches) > top_k:
                continue
            seen_brands.add(m.product.brand)
            picked.append(m)
            if len(picked) >= top_k:
                break
        return picked


_DUPE_INDEX_CACHE: tuple[tuple[str, ...], InciDupeIndex] | None = None


def get_dupe_index(items: list[tuple[Product, ProductAnalysis]]) -> InciDupeIndex:
    global _DUPE_INDEX_CACHE
    key = tuple(p.id for p, _ in items)
    if _DUPE_INDEX_CACHE is not None and _DUPE_INDEX_CACHE[0] == key:
        return _DUPE_INDEX_CACHE[1]
    idx = InciDupeIndex(items)
    _DUPE_INDEX_CACHE = (key, idx)
    return idx
