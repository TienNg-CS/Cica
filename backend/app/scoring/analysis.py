"""Turn a Product into the facts the scorer needs (actives, irritants, flags)."""

from collections import OrderedDict
from dataclasses import dataclass, field, replace
from threading import Lock

from ..i18n import T
from ..models import ActiveClass, Category, Product
from . import kb

RINSE_OFF = {Category.cleanser, Category.makeup_remover}
# Fragrance, drying alcohol, essential oils and SLS each add this much irritation load.
# Kept below a typical active (2-4) so a fragranced sunscreen doesn't weigh like a retinoid.
IRRITANT_FLAG_POINTS = 0.5


@dataclass
class ProductAnalysis:
    product: Product
    # active class -> irritation points (strongest match wins)
    actives: dict[ActiveClass, float] = field(default_factory=dict)
    fragrance: bool = False
    fragrance_allergens: list[str] = field(default_factory=list)
    drying_alcohol: bool = False
    essential_oils: list[str] = field(default_factory=list)
    comedogenic: list[str] = field(default_factory=list)
    harsh_surfactants: list[str] = field(default_factory=list)
    # Strong actives present only in traces (below the ~1% line, strength not declared). They
    # are shown on the label but don't count as treatments, conflicts or irritation.
    trace_actives: dict[ActiveClass, list[str]] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.product.id

    @property
    def peel(self) -> bool:
        """An at-home peel, meant for once or twice a week: AHA declared at peel strength, or a
        product named as a peel that carries an acid or a retinoid in a working amount."""
        if self.rinse_off:
            return False
        if any(spec.name == ActiveClass.aha and (spec.percent or 0) >= kb.PEEL_AHA_PERCENT for spec in self.product.actives):
            return True
        name = kb.fold_vietnamese(self.product.name)
        named = kb.PEEL_NAME.search(name) is not None and kb.NOT_A_PEEL_NAME.search(name) is None
        return named and bool(self.active_classes & {ActiveClass.aha, ActiveClass.retinoid})

    @property
    def rinse_off(self) -> bool:
        return self.product.category in RINSE_OFF

    @property
    def active_classes(self) -> set[ActiveClass]:
        return set(self.actives)

    def irritation_load(self) -> float:
        """Irritation contribution of this product to one session."""
        load = sum(self.actives.values())
        irritant_flags = [self.fragrance, self.drying_alcohol, bool(self.essential_oils), bool(self.harsh_surfactants)]
        load += IRRITANT_FLAG_POINTS * sum(irritant_flags)
        # Rinse-off products stay on the skin for under a minute.
        return load * 0.5 if self.rinse_off else load

    def irritant_labels(self) -> list[str]:
        labels = []
        if self.fragrance:
            labels.append(T("hương liệu", "fragrance"))
        if self.drying_alcohol:
            labels.append(T("cồn khô", "drying alcohol"))
        if self.essential_oils:
            labels.append(T("tinh dầu", "essential oils"))
        if self.harsh_surfactants:
            labels.append(T("chất tẩy rửa mạnh (SLS)", "harsh surfactant (SLS)"))
        return labels


# Analysing the INCI list of every product on each catalog request (976 products, ~0.6 s) made the
# products page slow. The result depends only on the product's own data, so it is cached by that.
_CACHE_SIZE = 4096
_cache: OrderedDict[str, ProductAnalysis] = OrderedDict()
_cache_lock = Lock()


def analyze(product: Product) -> ProductAnalysis:
    key = product.model_dump_json()
    with _cache_lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
    if hit is None:
        hit = _analyze(product)
        with _cache_lock:
            _cache[key] = hit
            if len(_cache) > _CACHE_SIZE:
                _cache.popitem(last=False)
    # A fresh copy each time, so a caller can never change what the cache holds.
    return replace(
        hit,
        product=product,
        actives=dict(hit.actives),
        fragrance_allergens=list(hit.fragrance_allergens),
        essential_oils=list(hit.essential_oils),
        comedogenic=list(hit.comedogenic),
        harsh_surfactants=list(hit.harsh_surfactants),
        trace_actives={k: list(v) for k, v in hit.trace_actives.items()},
    )


def _analyze(product: Product) -> ProductAnalysis:
    result = ProductAnalysis(product=product)
    declared = {spec.name: spec.percent for spec in product.actives}
    line = kb.one_percent_line(product.ingredients)

    for position, raw in enumerate(product.ingredients):
        ing = kb.normalize_inci(raw)
        if not ing:
            continue
        d = kb.match_active(ing)
        if d is not None:
            percent = declared.get(d.cls)
            if percent is None:
                percent = kb.inci_percent(raw)
            if kb.is_trace(d.cls, position, line, declared, raw):
                result.trace_actives.setdefault(d.cls, []).append(raw)
            else:
                points = kb.adjust_points(d.cls, d.points, percent)
                result.actives[d.cls] = max(points, result.actives.get(d.cls, 0))
        if ing in kb.FRAGRANCE:
            result.fragrance = True
        if ing in kb.FRAGRANCE_ALLERGENS:
            result.fragrance_allergens.append(raw)
        if kb.is_drying_alcohol(ing) and position < kb.DRYING_ALCOHOL_MAX_POSITION:
            result.drying_alcohol = True
        if kb.is_essential_oil(ing):
            result.essential_oils.append(raw)
        if any(p in ing for p in kb.COMEDOGENIC):
            result.comedogenic.append(raw)
        if any(p in ing for p in kb.HARSH_SURFACTANTS):
            result.harsh_surfactants.append(raw)

    # Actives declared explicitly but missing from (or abbreviated in) the INCI list.
    for cls, percent in declared.items():
        if cls not in result.actives:
            base = kb.DEFAULT_POINTS.get(cls, 0)
            result.actives[cls] = kb.adjust_points(cls, base, percent)

    # Plant oils (no single INCI name): an oil product, or an oil among the first three ingredients.
    # A little seed oil further down a serum doesn't make it a nourishing oil.
    oils = [(i, raw) for i, raw in enumerate(product.ingredients) if kb.is_plant_oil(kb.normalize_inci(raw))]
    is_oil = product.texture is not None and product.texture.value == "oil"
    if any(i < kb.PLANT_OIL_TOP for i, _ in oils) or (is_oil and oils):
        result.actives[ActiveClass.plant_oil] = 0
    elif oils:
        result.trace_actives[ActiveClass.plant_oil] = [raw for _, raw in oils]

    # UV filters make a sunscreen step only in a sunscreen or a product sold with an SPF; elsewhere
    # (titanium dioxide in a clay mask, zinc oxide in a healing cream) they are pigments or minor.
    spf = product.category == Category.sunscreen or kb.SPF_NAME.search(product.name.lower()) is not None
    if ActiveClass.uv_filter in result.actives and not spf:
        del result.actives[ActiveClass.uv_filter]
        result.trace_actives.setdefault(ActiveClass.uv_filter, [])

    # Pimple patches and peeling gels are told by their name (their INCI is generic).
    name = kb.fold_vietnamese(product.name)
    if product.category == Category.treatment and kb.PATCH_NAME.search(name):
        result.actives[ActiveClass.hydrocolloid] = 0
    if kb.PEELING_GEL_NAME.search(name):
        result.actives[ActiveClass.peeling_gel] = 0

    # Liposome encapsulation releases a retinoid slowly, so it irritates a little less.
    if ActiveClass.liposome in result.actives and result.actives.get(ActiveClass.retinoid, 0) > 1:
        result.actives[ActiveClass.retinoid] -= 1

    # A class found both in a real amount and in traces counts once, as the real amount.
    for cls in list(result.trace_actives):
        if cls in result.actives:
            del result.trace_actives[cls]
    return result
