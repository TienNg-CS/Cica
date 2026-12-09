"""Allergies and ingredients a person wants to avoid.

A profile can name common allergen groups (parabens, MI/MCI...), actives the skin reacts to,
and any ingredient by its INCI name. `find` returns what a product contains from that list;
the scorer, the catalog filter and the ingredient explanations all use it.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from .. import labels as L
from ..models import ActiveClass, AllergenGroup, Product, Profile
from . import kb

G = AllergenGroup


def _any(*patterns: str) -> Callable[[str], bool]:
    return lambda ing: any(p in ing for p in patterns)


GROUP_MATCHERS: dict[AllergenGroup, Callable[[str], bool]] = {
    G.essential_oil: kb.is_essential_oil,
    G.drying_alcohol: kb.is_drying_alcohol,
    G.paraben: _any("paraben"),
    G.isothiazolinone: _any("isothiazolinone"),
    G.formaldehyde_releaser: _any(
        "dmdm hydantoin",
        "imidazolidinyl urea",
        "diazolidinyl urea",
        "quaternium-15",
        "bronopol",
        "2-bromo-2-nitropropane-1,3-diol",
        "sodium hydroxymethylglycinate",
        "benzylhemiformal",
        "methenamine",
    ),
    G.lanolin: _any("lanolin"),
    # "dipropylene glycol" is a different ingredient.
    G.propylene_glycol: lambda ing: re.search(r"(^|[^a-z])propylene glycol", ing) is not None,
    G.cocamidopropyl_betaine: _any("cocamidopropyl betaine"),
    G.sulfate: lambda ing: re.search(r"(lauryl|laureth|coco|myreth|pareth)[ -]?sulfate|olefin sulfonate", ing) is not None,
    G.chemical_uv_filter: _any(
        "methoxycinnamate",
        "octinoxate",
        "octocrylene",
        "homosalate",
        "avobenzone",
        "butyl methoxydibenzoylmethane",
        "benzophenone",
        "oxybenzone",
        "ethylhexyl salicylate",
        "octisalate",
        "ethylhexyl triazone",
        "diethylamino hydroxybenzoyl",
        "bis-ethylhexyloxyphenol",
        "methylene bis-benzotriazolyl",
        "drometrizole",
        "terephthalylidene",
        "methoxypropylamino cyclohexenylidene",
        "polysilicone-15",
        "phenylbenzimidazole",
    ),
}


@dataclass(frozen=True)
class Avoid:
    groups: frozenset[AllergenGroup] = frozenset()
    actives: frozenset[ActiveClass] = frozenset()
    terms: tuple[str, ...] = ()  # as typed, for display

    @classmethod
    def of(cls, profile: Profile) -> "Avoid":
        return cls.build(profile.allergens, profile.avoid_actives, profile.avoid_ingredients)

    @classmethod
    def build(cls, groups=(), actives=(), terms=()) -> "Avoid":
        clean = tuple(dict.fromkeys(t.strip() for t in terms if len(kb.normalize_inci(t)) >= 3))
        return cls(frozenset(groups), frozenset(actives), clean)

    def __bool__(self) -> bool:
        return bool(self.groups or self.actives or self.terms)

    def reasons(self, ingredient: str) -> list[str]:
        """Labels of everything on the list that this one (raw) INCI name matches."""
        ing = kb.normalize_inci(ingredient)
        if not ing:
            return []
        found = [L.ALLERGEN[g] for g in sorted(self.groups, key=lambda g: g.value) if GROUP_MATCHERS[g](ing)]
        d = kb.match_active(ing)
        if d is not None and d.cls in self.actives:
            found.append(L.ACTIVE[d.cls])
        found += [t for t in self.terms if kb.normalize_inci(t) in ing]
        return found


@dataclass
class Hit:
    label: str
    ingredients: list[str] = field(default_factory=list)


def find(product: Product, avoid: Avoid) -> list[Hit]:
    """What this product contains from the avoid list, one entry per item on the list."""
    if not avoid:
        return []
    hits: dict[str, Hit] = {}
    for raw in product.ingredients:
        for label in avoid.reasons(raw):
            hits.setdefault(label, Hit(label)).ingredients.append(raw)
    # Actives declared by the maker but missing from (or abbreviated in) the INCI list.
    for spec in product.actives:
        if spec.name in avoid.actives:
            hits.setdefault(L.ACTIVE[spec.name], Hit(L.ACTIVE[spec.name]))
    return list(hits.values())


def summary(hits: list[Hit]) -> str:
    """'Paraben (Methylparaben), Retinoid' for messages."""
    parts = []
    for h in hits:
        shown = [i for i in h.ingredients if i.lower() != h.label.lower()][:2]
        parts.append(f"{h.label} ({', '.join(shown)})" if shown else h.label)
    return ", ".join(parts)
