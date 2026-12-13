"""Deterministic routine scoring.

`score(profile, routine, products)` is a pure function: the same inputs always
give the same result, and changing any product or any profile field simply
means calling it again. No database, network or LLM access happens here.
"""

import math
import re
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from .. import labels as L
from ..i18n import T, Labels
from ..models import (
    Category,
    Concern,
    CriterionScore,
    Experience,
    Fix,
    Makeup,
    Weather,
    Issue,
    Product,
    ProductScore,
    Profile,
    Routine,
    ScoreResult,
    Sensitivity,
    SkinType,
    Texture,
)
from ..models import ALL_DAYS
from ..models import ActiveClass as A
from . import allergens, kb, rules, schedule
from .analysis import ProductAnalysis, analyze

ROUTINE_WEIGHTS = {
    "skin_fit": 0.25,
    "irritation": 0.20,
    "conflicts": 0.20,
    "completeness": 0.15,
    "concerns": 0.10,
    "structure": 0.05,
    "budget": 0.05,
}
ROUTINE_LABELS = Labels({
    "skin_fit": ("Độ hợp da", "Skin fit"),
    "irritation": ("Mức kích ứng", "Irritation"),
    "conflicts": ("Xung đột hoạt chất", "Active conflicts"),
    "completeness": ("Độ đầy đủ các bước", "Completeness"),
    "concerns": ("Đáp ứng mối lo", "Concerns covered"),
    "structure": ("Thứ tự & cấu trúc", "Order & structure"),
    "budget": ("Ngân sách", "Budget"),
})
# Issues pull the total into a band instead of hard-capping it, so the score still moves
# with every change: a routine with a "danger" issue lands in 50-69 ("Cần điều chỉnh" at best),
# one with a warning in 70-84 ("Khá ổn" at best). Being over budget doesn't trigger this:
# it is a preference and already has its own criterion.
DANGER_BAND = (50, 69)
WARNING_BAND = (70, 84)
UNCAPPED_WARNINGS = {"over_budget"}
# ...unless the routine costs far more than the budget: then it can't be a "great fit" for this person.
OVER_BUDGET_CAP_SHARE = 0.25


def _compress(total: float, band: tuple[int, int]) -> float:
    floor, cap = band
    if total <= floor:
        return total
    return floor + (total - floor) * (cap - floor) / (100 - floor)

PRODUCT_WEIGHTS = {"fit": 0.45, "compatibility": 0.30, "concerns": 0.15, "value": 0.10}
FUNCTIONAL_CATEGORIES = {Category.toner, Category.essence, Category.serum, Category.treatment, Category.eye_cream}

IRRITATION_TOLERANCE = {Experience.beginner: 4, Experience.intermediate: 6, Experience.advanced: 8}
SENSITIVITY_OFFSET = {Sensitivity.low: 0, Sensitivity.medium: 1, Sensitivity.high: 2}

TEXTURE_FIT_LEAVE_ON: dict[SkinType, dict[Texture, int]] = {
    SkinType.oily: {Texture.gel: 10, Texture.liquid: 5, Texture.foam: 5, Texture.cream: -5, Texture.oil: -10, Texture.balm: -15},
    SkinType.dry: {Texture.cream: 10, Texture.balm: 10, Texture.lotion: 5, Texture.oil: 5},
    SkinType.combination: {Texture.gel: 5, Texture.lotion: 5, Texture.liquid: 5, Texture.oil: -5, Texture.balm: -10},
    SkinType.normal: {},
}
TEXTURE_FIT_RINSE_OFF: dict[SkinType, dict[Texture, int]] = {
    SkinType.oily: {Texture.gel: 5, Texture.foam: 5},
    SkinType.dry: {Texture.foam: -10, Texture.lotion: 5, Texture.cream: 5, Texture.oil: 5},
    SkinType.combination: {Texture.gel: 5},
    SkinType.normal: {},
}


# Leave-on textures for the climate, on top of the skin type: heavy creams sit badly in humid heat,
# and gels alone are thin for dry, cold air. Air conditioning dries the air but not much.
TEXTURE_FIT_WEATHER: dict[Weather, dict[Texture, int]] = {
    Weather.hot_humid: {Texture.gel: 5, Texture.cream: -5, Texture.balm: -10, Texture.oil: -5},
    Weather.cold_dry: {Texture.cream: 5, Texture.balm: 5},
    Weather.ac_office: {},
}
WEATHER_PHRASE = {
    Weather.hot_humid: ("trời nóng ẩm", "hot, humid weather"),
    Weather.cold_dry: ("trời hanh khô", "cold, dry weather"),
    Weather.ac_office: ("phòng máy lạnh", "air conditioning"),
}


class UnknownProductsError(ValueError):
    def __init__(self, ids: list[str]):
        self.ids = ids
        super().__init__(f"Unknown product ids: {', '.join(ids)}")


@dataclass
class _Session:
    """Steps used together: the morning, or a group of evenings with the same products."""

    kind: str  # "am" | "pm"
    days: list[int]  # nights this applies to (all 7 for the morning)
    items: list[ProductAnalysis]

    @property
    def label(self) -> str:
        return schedule.when(self.kind, self.days)


@dataclass
class _Finding:
    severity: str
    code: str
    kind: str
    ids: list[str]
    penalty: int
    text: Callable[[str], str]  # message for a given "when" label
    days: set[int] = field(default_factory=set)
    fix: Fix | None = None


@dataclass
class _Ctx:
    profile: Profile
    routine: Routine
    analyses: dict[str, ProductAnalysis]
    sessions: list[_Session]
    fits: dict[str, tuple[int, list[tuple[int, str]]]]
    issues: list[Issue] = field(default_factory=list)
    # product id -> list of (penalty, message) from rules that involve it
    product_penalties: dict[str, list[tuple[int, str]]] = field(default_factory=lambda: defaultdict(list))

    def issue(self, severity: str, code: str, message: str, session: str | None = None,
              ids: list[str] | None = None, days: list[int] | None = None, fix: Fix | None = None):
        self.issues.append(Issue(severity=severity, code=code, message=message, session=session,
                                 product_ids=ids or [], days=sorted(days or []), fix=fix))

    def penalize(self, pid: str, points: int, message: str):
        if (points, message) not in self.product_penalties[pid]:
            self.product_penalties[pid].append((points, message))

    @property
    def am(self) -> _Session:
        return self.sessions[0]

    @property
    def pm_sessions(self) -> list[_Session]:
        return self.sessions[1:]


class _Findings:
    """Collects the same problem found on several nights into one issue."""

    def __init__(self, ctx: _Ctx):
        self.ctx = ctx
        self.items: dict[tuple, _Finding] = {}

    def add(self, key: tuple, session: _Session, **data) -> _Finding:
        found = self.items.get(key)
        if found is None:
            found = self.items[key] = _Finding(kind=session.kind, **data)
        found.days |= set(session.days)
        return found

    def emit(self) -> tuple[int, list[str]]:
        """Create the issues; return (total penalty, messages)."""
        penalty, messages = 0, []
        for f in self.items.values():
            days = sorted(f.days)
            message = f.text(schedule.when(f.kind, days))
            penalty += f.penalty
            messages.append(message)
            every_night = f.kind == "am" or len(days) == 7
            self.ctx.issue(f.severity, f.code, message, f.kind, f.ids, [] if every_night else days, f.fix)
        return penalty, messages


# ---------------------------------------------------------------- helpers


def _clamp(value: float) -> int:
    return int(max(0, min(100, round(value))))


def _vnd(amount: int) -> str:
    return T(f"{amount:,}".replace(",", ".") + "đ", f"{amount:,} ₫")


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _unique(items: list[ProductAnalysis]) -> list[ProductAnalysis]:
    seen: dict[str, ProductAnalysis] = {}
    for a in items:
        seen.setdefault(a.id, a)
    return list(seen.values())


def concerns_addressed(a: ProductAnalysis, concerns: list[Concern]) -> list[Concern]:
    classes = a.active_classes
    return [c for c in concerns if classes & set(kb.CONCERN_ACTIVES[c])]


def grade(total: int) -> str:
    if total >= 85:
        return T("Rất phù hợp", "Great fit")
    if total >= 70:
        return T("Khá ổn", "Good")
    if total >= 50:
        return T("Cần điều chỉnh", "Needs changes")
    return T("Chưa phù hợp", "Poor fit")


# ---------------------------------------------------------------- product fit


def _tolerates(skin: SkinType, made_for: list[SkinType]) -> bool:
    if skin == SkinType.normal:
        return True
    if skin == SkinType.combination:
        return bool({SkinType.oily, SkinType.dry, SkinType.normal} & set(made_for))
    return False


def fit_details(a: ProductAnalysis, profile: Profile) -> tuple[int, list[tuple[int, str]]]:
    """How well one product suits this profile, independent of the rest of the routine.

    Returns the score and a list of (delta, reason) pairs; negative deltas are drawbacks.
    """
    p = a.product
    st = profile.skin_type
    sens = profile.sensitivity
    notes: list[tuple[int, str]] = []
    skin_label = L.SKIN_TYPE[st].lower()

    def add(delta: int, reason: str):
        notes.append((delta, reason))

    hits = allergens.find(p, allergens.Avoid.of(profile))
    if hits:
        found = allergens.summary(hits)
        add(-50, T(f"Chứa thứ bạn dị ứng hoặc muốn tránh: {found}", f"Contains something you are allergic to or avoid: {found}"))

    if p.texture:
        table = TEXTURE_FIT_RINSE_OFF if a.rinse_off else TEXTURE_FIT_LEAVE_ON
        delta = table[st].get(p.texture, 0)
        texture_label = L.TEXTURE[p.texture].lower()
        if not a.rinse_off:
            w = TEXTURE_FIT_WEATHER[profile.weather].get(p.texture, 0)
            vi_w, en_w = WEATHER_PHRASE[profile.weather]
            if w > 0:
                add(w, T(f"Kết cấu {texture_label} hợp {vi_w}", f"{_cap(texture_label)} texture suits {en_w}"))
            elif w < 0:
                add(w, T(f"Kết cấu {texture_label} dễ bí, nặng mặt khi {vi_w}", f"{_cap(texture_label)} texture can feel heavy in {en_w}"))
        if delta > 0:
            add(delta, T(f"Kết cấu {texture_label} hợp {skin_label}", f"{_cap(texture_label)} texture suits {skin_label}"))
        elif delta < 0:
            add(delta, T(f"Kết cấu {texture_label} có thể không hợp {skin_label}", f"{_cap(texture_label)} texture may not suit {skin_label}"))

    if p.skin_types:
        if st in p.skin_types:
            add(10, T(f"Nhà sản xuất khuyên dùng cho {skin_label}", f"Recommended by the maker for {skin_label}"))
        elif _tolerates(st, p.skin_types):
            # Normal skin handles products made for other skin types; combination skin has an oily
            # T-zone and normal-to-dry cheeks, so products for either suit part of the face.
            pass
        else:
            add(-10, T(f"Nhà sản xuất không hướng sản phẩm này tới {skin_label}", f"The maker does not target {skin_label}"))

    if a.comedogenic and (st in (SkinType.oily, SkinType.combination) or Concern.acne in profile.concerns):
        add(-15, T("Có thành phần dễ gây bít tắc", "Contains pore-clogging ingredients") + f" ({', '.join(a.comedogenic[:2])})")

    if a.fragrance:
        if profile.avoid_fragrance:
            add(-25, T("Có hương liệu, trong khi bạn muốn tránh hương liệu", "Contains fragrance, which you want to avoid"))
        elif sens == Sensitivity.high:
            add(-20, T("Có hương liệu, dễ kích ứng da rất nhạy cảm", "Contains fragrance, which easily irritates very sensitive skin"))
        elif sens == Sensitivity.medium:
            add(-8, T("Có hương liệu, nên thử trước nếu da hơi nhạy cảm", "Contains fragrance; patch test first if your skin is somewhat sensitive"))
    elif a.fragrance_allergens and (sens == Sensitivity.high or profile.avoid_fragrance):
        add(-5, T("Có thành phần tạo mùi dễ gây dị ứng", "Contains allergenic scent ingredients") + " (" + ", ".join(a.fragrance_allergens[:2]) + ")")

    if a.essential_oils and sens != Sensitivity.low:
        add(-15 if sens == Sensitivity.high else -8, T("Có tinh dầu, dễ kích ứng da nhạy cảm", "Contains essential oils, which can irritate sensitive skin"))

    dry_air = profile.weather == Weather.cold_dry
    if a.drying_alcohol and (st == SkinType.dry or sens == Sensitivity.high or dry_air):
        add(-15, T("Có cồn khô ở vị trí cao trong bảng thành phần, dễ làm da khô hoặc kích ứng", "Drying alcohol high in the ingredient list may dry out or irritate the skin"))

    if a.harsh_surfactants and (st == SkinType.dry or sens != Sensitivity.low or dry_air):
        add(-15, T("Có chất tẩy rửa mạnh (SLS), dễ làm khô da", "Contains a harsh surfactant (SLS) that can dry the skin"))

    if A.clay in a.actives and not a.rinse_off and (st == SkinType.dry or dry_air):
        add(-10, T("Có đất sét hút dầu, dễ làm khô da khô", "Contains oil-absorbing clay, which can dry out dry skin"))

    strength = 0 if a.rinse_off else max(a.actives.values(), default=0)
    if strength >= 3:
        if profile.experience == Experience.beginner:
            add(-10, T("Hoạt chất mạnh; người mới nên bắt đầu vài lần mỗi tuần", "Strong active; beginners should start a few times a week"))
        if sens == Sensitivity.high:
            add(-10, T("Hoạt chất mạnh, cần thận trọng với da rất nhạy cảm", "Strong active; take care with very sensitive skin"))

    # Rinse-off products barely stay on the skin, so they don't earn the concern bonus.
    matched = [] if a.rinse_off else concerns_addressed(a, profile.concerns)
    if matched:
        add(min(15, 5 * len(matched)), T("Hỗ trợ: ", "Helps with: ") + ", ".join(L.CONCERN[c] for c in matched))

    return _fit_value(fit_raw(notes)), notes


# A product with nothing for or against it scores FIT_BASE. Bonuses (maker targets this skin type,
# texture suits the skin and the climate, actives for the person's concerns) used to add up straight
# past 100, so dozens of products tied at 100 and the ranking said nothing. Above the base each
# further bonus now counts for less, so 100 is never reached and better products still rank higher.
FIT_BASE = 80
FIT_BONUS_SCALE = 20


def fit_raw(notes: list[tuple[int, str]]) -> int:
    """The base plus every bonus and drawback, before the curve; use it to rank products."""
    return FIT_BASE + sum(d for d, _ in notes)


def _fit_value(raw: int) -> int:
    if raw <= FIT_BASE:
        return _clamp(raw)
    headroom = 100 - FIT_BASE
    return _clamp(FIT_BASE + headroom * (1 - math.exp(-(raw - FIT_BASE) / FIT_BONUS_SCALE)))


def product_fit(a: ProductAnalysis, profile: Profile) -> tuple[int, list[str]]:
    value, notes = fit_details(a, profile)
    return value, [reason for _, reason in notes]


# ---------------------------------------------------------------- routine criteria


def _disp(product: Product) -> str:
    from .. import repository

    return repository.localized_name(product)


def _allergens(ctx: _Ctx) -> None:
    """One danger issue per product that contains something on the person's avoid list."""
    avoid = allergens.Avoid.of(ctx.profile)
    # Fragrance is its own profile flag, but the quiz lists it with the allergens, so it warns the same way.
    avoid_fragrance = ctx.profile.avoid_fragrance
    if not avoid and not avoid_fragrance:
        return
    for pid, a in ctx.analyses.items():
        hits = allergens.find(a.product, avoid)
        if avoid_fragrance and a.fragrance:
            found_in = [raw for raw in a.product.ingredients if kb.normalize_inci(raw) in kb.FRAGRANCE]
            hits.insert(0, allergens.Hit(T("Hương liệu", "Fragrance"), found_in))
        if not hits:
            continue
        name = _disp(a.product)
        found = allergens.summary(hits)
        ctx.issue(
            "danger", "allergen",
            T(f"{name} chứa {found}, nằm trong danh sách dị ứng/cần tránh của bạn. Nên đổi sang sản phẩm khác.",
              f"{name} contains {found}, which is on your allergy/avoid list. Swap it for another product."),
            ids=[pid],
            fix=Fix(label=T(f"Bỏ {name} khỏi routine", f"Remove {name} from the routine"), remove=[pid]),
        )


def _skin_fit(ctx: _Ctx) -> CriterionScore:
    _allergens(ctx)
    fits = ctx.fits
    value = sum(s for s, _ in fits.values()) / len(fits)
    reasons = []
    for pid, (s, notes) in sorted(fits.items(), key=lambda kv: kv[1][0]):
        if s < 70:
            drawbacks = [r[:1].lower() + r[1:] for d, r in sorted(notes) if d < 0]
            detail = "; ".join(drawbacks[:2]) or T("chưa thật sự phù hợp", "not a great match")
            reasons.append(f"{_disp(ctx.analyses[pid].product)}: {detail}")
    if not reasons:
        reasons.append(T("Các sản phẩm đều khá hợp với làn da của bạn", "All products suit your skin fairly well"))
    return _criterion("skin_fit", value, reasons[:4])


def _irritation(ctx: _Ctx) -> CriterionScore:
    profile = ctx.profile
    tolerance = max(1, IRRITATION_TOLERANCE[profile.experience] - SENSITIVITY_OFFSET[profile.sensitivity])
    scores, reasons = [], []
    findings = _Findings(ctx)
    for session in ctx.sessions:
        items = _unique(session.items)
        if not items:
            continue
        load = sum(a.irritation_load() for a in items)
        reasons.append(_cap(T(f"{session.label}: mức kích ứng {load:g} / ngưỡng {tolerance} của bạn".replace(".", ","),
                                f"{session.label}: irritation {load:g} / your limit {tolerance}")))
        heavy = [a for a in items if a.irritation_load() >= 1]
        # A peel is strong by design; on its own on a peel evening that is how it should be used, and
        # how often it is used is judged in _peels.
        if load <= tolerance or (session.kind == "pm" and len(heavy) == 1 and heavy[0].peel):
            scores.append(100)
            continue
        scores.append(_clamp(100 - 15 * (load - tolerance)))
        names = ", ".join(_disp(a.product) for a in heavy)
        if len(heavy) == 1 and session.kind == "pm" and len(session.days) <= 2:
            # Already used on at most two evenings: "use it less often" would be no advice at all.
            text = lambda when, name=names, load=load: _cap(T(
                f"{when}: {name} khá mạnh với làn da của bạn (mức kích ứng {f'{load:g}'.replace('.', ',')}, ngưỡng {tolerance}), "
                "dù đã dùng thưa. Nên đổi sang bản dịu hơn hoặc nồng độ thấp hơn.",
                f"{when}: {name} is strong for your skin (irritation {load:g}, limit {tolerance}) even used this rarely. "
                "Switch to a gentler or lower-strength product.",
            ))
        elif len(heavy) == 1:
            text = lambda when, name=names, load=load: _cap(T(
                f"{when}: riêng {name} đã khá mạnh với làn da của bạn (mức kích ứng {f'{load:g}'.replace('.', ',')}, ngưỡng {tolerance}). "
                "Nên dùng thưa hơn hoặc chọn sản phẩm dịu hơn.",
                f"{when}: {name} alone is strong for your skin (irritation {load:g}, limit {tolerance}). "
                "Use it less often or pick a gentler product.",
            ))
        else:
            text = lambda when, names=names: _cap(T(
                f"{when} có nhiều thành phần dễ kích ứng ({names}). "
                "Với làn da của bạn, nên bớt một sản phẩm hoặc dùng xen kẽ các ngày.",
                f"{when}: several irritating products together ({names}). "
                "For your skin, drop one or alternate them on different days.",
            ))
        found = findings.add(
            ("irritation", session.kind, tuple(sorted(a.id for a in heavy))), session,
            severity="danger" if load - tolerance >= 3 else "warning", code="irritation_overload",
            ids=[a.id for a in heavy], penalty=0, text=text,
        )
        strong_heavy = [a for a in heavy if a.active_classes & schedule.NIGHT_ACTIVES and not a.rinse_off]
        if session.kind == "pm" and len(strong_heavy) == 2:
            found.fix = _split_fix(ctx, strong_heavy[0], strong_heavy[1], "pm")
    findings.emit()

    # Skin cycling: how many nights a week carry a strong active.
    weekly_penalty = _active_nights(ctx, reasons) + _peels(ctx, reasons)
    value = (min(scores) if scores else 100) - weekly_penalty
    return _criterion("irritation", value, reasons)


PEEL_PENALTY_PER_EXTRA_NIGHT = 10
AHA_AM_PENALTY = 15


def _peels(ctx: _Ctx, reasons: list[str]) -> int:
    """At-home peels (AHA 20% or more) belong on one or two evenings a week."""
    profile = ctx.profile
    allowed = 1 if profile.experience == Experience.beginner or profile.sensitivity == Sensitivity.high else 2
    penalty = 0
    for pid, a in ctx.analyses.items():
        if A.peeling_gel in a.actives and not a.peel:
            penalty += _peeling_gel(ctx, pid, a, allowed + 1, reasons)
            continue
        if not a.peel:
            continue
        name = _disp(a.product)
        in_am = pid in ctx.routine.am
        nights = 7 if in_am else (len(ctx.routine.days_for(pid)) if pid in ctx.routine.pm else 0)
        if nights <= allowed:
            reasons.append(T(f"{name}: peel {nights} tối/tuần, đúng mức", f"{name}: peel {nights} night(s) a week, as it should be"))
            continue
        extra = nights - allowed
        penalty += min(40, PEEL_PENALTY_PER_EXTRA_NIGHT * extra)
        plan = {pid: schedule.CYCLE_PATTERNS[allowed]}
        if in_am:
            message = T(
                f"{name} là peel nồng độ cao (AHA từ {kb.PEEL_AHA_PERCENT}%), không nên dùng buổi sáng mỗi ngày. "
                f"Chuyển sang buổi tối, tối đa {allowed} tối/tuần.",
                f"{name} is a strong peel (AHA {kb.PEEL_AHA_PERCENT}%+), not for every morning. "
                f"Use it in the evening, at most {allowed} night(s) a week.",
            )
            fix = Fix(label=_move_label(a), move_to_pm=[pid])
        else:
            message = T(
                f"{name} là peel nồng độ cao (AHA từ {kb.PEEL_AHA_PERCENT}%) nhưng đang dùng {nights} tối/tuần; "
                f"với làn da của bạn chỉ nên {allowed} tối/tuần để da kịp phục hồi.",
                f"{name} is a strong peel (AHA {kb.PEEL_AHA_PERCENT}%+) used {nights} nights a week; "
                f"your skin should have it at most {allowed} night(s) a week to recover.",
            )
            fix = Fix(label=T(f"Chỉ dùng {name} {allowed} tối/tuần", f"Use {name} {allowed} night(s) a week"), pm_days=plan)
        reasons.append(message)
        ctx.issue("danger" if extra >= 3 else "warning", "peel_frequency", message, "am" if in_am else "pm", [pid], fix=fix)
        ctx.penalize(pid, min(40, PEEL_PENALTY_PER_EXTRA_NIGHT * extra), T("Peel dùng quá thường xuyên", "Peel used too often"))
    return penalty


def _peeling_gel(ctx: _Ctx, pid: str, a: ProductAnalysis, allowed: int, reasons: list[str]) -> int:
    """Rub-off peeling gels are gentler than acid peels, but still not for every day."""
    name = _disp(a.product)
    in_am = pid in ctx.routine.am
    nights = 7 if in_am else (len(ctx.routine.days_for(pid)) if pid in ctx.routine.pm else 0)
    if nights <= allowed:
        return 0
    extra = nights - allowed
    message = T(
        f"{name} là gel tẩy da chết, chỉ nên dùng {allowed} lần/tuần; dùng {nights} lần/tuần dễ làm mỏng, yếu da.",
        f"{name} is an exfoliating gel, best {allowed} times a week; {nights} times a week can thin and weaken skin.",
    )
    reasons.append(message)
    fix = (
        Fix(label=_move_label(a), move_to_pm=[pid])
        if in_am
        else Fix(label=T(f"Chỉ dùng {name} {allowed} tối/tuần", f"Use {name} {allowed} nights a week"), pm_days={pid: schedule.CYCLE_PATTERNS[allowed]})
    )
    ctx.issue("warning", "peeling_gel_frequency", message, "am" if in_am else "pm", [pid], fix=fix)
    ctx.penalize(pid, min(20, 5 * extra), T("Tẩy da chết quá thường xuyên", "Exfoliated too often"))
    return min(20, 5 * extra)


def _active_nights(ctx: _Ctx, reasons: list[str]) -> int:
    """Warn when strong actives are used on more nights than this skin should handle."""
    def strong(a: ProductAnalysis) -> bool:
        return not a.rinse_off and bool(a.active_classes & schedule.NIGHT_ACTIVES)

    daily_am = any(strong(a) for a in ctx.am.items)
    nights = {d for s in ctx.pm_sessions for d in s.days if any(strong(a) for a in s.items)}
    active = 7 if daily_am else len(nights)
    allowed = schedule.allowed_active_nights(ctx.profile)
    if active == 0:
        return 0
    reasons.append(T(f"Hoạt chất mạnh (retinoid, AHA/BHA, BPO): {active} tối/tuần, phù hợp với bạn tối đa {allowed} tối",
                      f"Strong actives (retinoid, AHA/BHA, BPO): {active} nights a week; up to {allowed} suit you"))
    if active <= allowed:
        return 0

    pm_strong = list(dict.fromkeys(a.id for s in ctx.pm_sessions for a in s.items if strong(a)))
    # Exfoliants first, as in the classic cycle (exfoliate night, then retinoid night).
    pm_strong.sort(key=lambda pid: 0 if ctx.analyses[pid].active_classes & schedule.EXFOLIANTS else 1)
    fix = None
    if pm_strong and not daily_am:
        plan = schedule.cycling_plan(pm_strong, allowed)
        fix = Fix(label=T(f"Áp dụng lịch skin cycling {allowed} tối/tuần", f"Apply a {allowed}-night skin cycling plan"), pm_days=plan)
    extra = active - allowed
    message = T(
        f"Có {active} tối/tuần dùng hoạt chất mạnh; với làn da của bạn nên tối đa {allowed} tối, "
        "các tối còn lại để da phục hồi (skin cycling).",
        f"Strong actives on {active} nights a week; your skin should have at most {allowed}, "
        "with the other nights for recovery (skin cycling).",
    )
    if daily_am:
        message += T(" Hoạt chất mạnh buổi sáng được tính là dùng mỗi ngày.", " A strong active in the morning counts as every day.")
    ctx.issue("warning" if extra > 2 else "info", "too_many_active_nights", message, "pm", pm_strong, fix=fix)
    return 8 * extra


def _pm_preferred(a: ProductAnalysis) -> bool:
    return bool(a.active_classes & {A.retinoid, A.aha, A.bha})


def _move_label(a: ProductAnalysis) -> str:
    n = _disp(a.product)
    return T(f"Chuyển {n} sang buổi tối", f"Move {n} to the evening")


def _misplaced(a: ProductAnalysis, kind: str) -> bool:
    """True when this type of product only belongs in the other session (see rules.SESSION_RULES)."""
    rule = rules.SESSION_RULES.get(a.product.category)
    return rule is not None and rule.belongs != kind


def _session_fix(ctx: _Ctx, a: ProductAnalysis, belongs: str) -> Fix:
    """Move a product to the session it belongs in, or just drop it from the wrong one if it is already there."""
    name = _disp(a.product)
    if belongs == "am":
        label = (T(f"Bỏ {name} khỏi buổi tối", f"Remove {name} from the evening") if a.id in ctx.routine.am
                 else T(f"Chuyển {name} sang buổi sáng", f"Move {name} to the morning"))
        return Fix(label=label, move_to_am=[a.id])
    label = (T(f"Bỏ {name} khỏi buổi sáng", f"Remove {name} from the morning") if a.id in ctx.routine.pm
             else _move_label(a))
    return Fix(label=label, move_to_pm=[a.id])


def _split_fix(ctx: _Ctx, a: ProductAnalysis, b: ProductAnalysis, kind: str) -> Fix:
    """Suggest using two conflicting products on different occasions."""
    if kind == "am":
        mover = a if _pm_preferred(a) else b
        return Fix(label=_move_label(mover), move_to_pm=[mover.id])
    # Keep the product used on more nights (or the stronger one); move the other.
    keep, move = sorted(
        (a, b), key=lambda x: (-len(ctx.routine.days_for(x.id)), -x.irritation_load())
    )
    keep_days, move_days = schedule.split_days(ctx.routine.days_for(keep.id), ctx.routine.days_for(move.id))
    return Fix(
        label=T("Tách sang ngày khác: ", "Use on different nights: ")
        + f"{_disp(keep.product)} {schedule.days_text(keep_days)}, {_disp(move.product)} {schedule.days_text(move_days)}",
        pm_days={keep.id: keep_days, move.id: move_days},
    )


def _conflict_message(matched: list[rules.ConflictRule]) -> str:
    """One text for every rule two products break: each risk once, then the advice once.

    A retinoid next to an AHA/BHA/PHA peel breaks three rules, two of which share the same
    message; listed separately they read as three warnings about one pair.
    """
    risks: list[str] = []
    advice: list[str] = []
    for rule in matched:
        first, *rest = re.split(r"(?<=\.)\s+", rule.message.strip())
        if first not in risks:
            risks.append(first)
        advice.extend(s for s in rest if s not in advice)
    return " ".join(risks + advice)


def _conflicts(ctx: _Ctx) -> CriterionScore:
    findings = _Findings(ctx)
    for session in ctx.sessions:
        leave_on = [a for a in _unique(session.items) if not a.rinse_off]
        classes = {a.id: rules.conflict_classes(a) for a in leave_on}
        for i, a in enumerate(leave_on):
            for b in leave_on[i + 1 :]:
                matched = [r for r in rules.CONFLICT_RULES if r.matches(classes[a.id], classes[b.id])]
                if not matched:
                    continue
                # One issue per pair, named after its most serious rule; the penalty stays the sum.
                main = max(matched, key=lambda r: (r.severity == "danger", r.penalty))
                found = findings.add(
                    ("pair", session.kind, a.id, b.id), session,
                    severity=main.severity, code=main.code, ids=[a.id, b.id],
                    penalty=sum(r.penalty for r in matched),
                    text=lambda when, a=a, b=b, matched=matched: _cap(
                        f"{when}: {_disp(a.product)} + {_disp(b.product)}. {_conflict_message(matched)}"
                    ),
                )
                found.fix = _split_fix(ctx, a, b, session.kind)
        for cls in sorted(kb.STRONG_ACTIVES | rules.SAME_CLASS_RULES.keys(), key=lambda c: c.value):
            holders = [a for a in leave_on if cls in a.actives]
            if len(holders) < 2:
                continue
            # The matrix says how bad two of the same class are (two retinoids: avoid outright).
            same = rules.SAME_CLASS_RULES.get(cls)
            found = findings.add(
                ("duplicate_active", session.kind, cls, tuple(a.id for a in holders)), session,
                severity=same.severity if same else "warning", code="duplicate_active",
                ids=[a.id for a in holders],
                penalty=max(rules.DUPLICATE_ACTIVE_PENALTY, same.penalty if same else 0),
                text=lambda when, n=len(holders), cls=cls, same=same: _cap(T(
                    f"{when} có {n} sản phẩm cùng chứa {L.ACTIVE[cls]}: dư thừa và dễ kích ứng.",
                    f"{when}: {n} products contain {L.ACTIVE[cls]}, which is redundant and irritating.",
                ) + (f" {same.message}" if same else "")),
            )
            if len(holders) == 2:
                found.fix = _split_fix(ctx, holders[0], holders[1], session.kind)

    penalty, reasons = findings.emit()
    for f in findings.items.values():
        when = schedule.when(f.kind, sorted(f.days))
        names = {pid: _disp(ctx.analyses[pid].product) for pid in f.ids}
        for pid in f.ids:
            others = ", ".join(n for other, n in names.items() if other != pid)
            label = (
                T(f"Xung đột với {others} ({when})", f"Conflicts with {others} ({when})")
                if f.code != "duplicate_active"
                else T(f"Trùng hoạt chất với {others} ({when})", f"Same active as {others} ({when})")
            )
            ctx.penalize(pid, f.penalty, label)
    if not reasons:
        reasons.append(T("Không phát hiện xung đột hoạt chất", "No active conflicts found"))
    return _criterion("conflicts", 100 - penalty, reasons)


def _completeness(ctx: _Ctx) -> CriterionScore:
    profile = ctx.profile
    am = ctx.am.items
    am_cats = {a.product.category for a in am}
    pm_all = [a for s in ctx.pm_sessions for a in s.items]
    pm_cats_any = {a.product.category for a in pm_all}
    cleansing = {Category.cleanser, Category.makeup_remover}
    penalty = 0
    reasons: list[str] = []

    def miss(points: int, severity: str, code: str, message: str, session: str, days: list[int] | None = None):
        nonlocal penalty
        penalty += points
        reasons.append(message)
        ctx.issue(severity, code, message, session, days=days)

    photosensitizing = any(
        a.active_classes & kb.PHOTOSENSITIZING for a in ctx.analyses.values() if not a.rinse_off
    )
    evening_sunscreen = next((a for a in pm_all if a.product.category == Category.sunscreen), None)
    # A moisturizer or other product sold with an SPF also covers the sunscreen step.
    spf_product = next((a for a in am if a.product.category != Category.sunscreen and A.uv_filter in a.actives and not a.rinse_off), None)
    if Category.sunscreen in am_cats:
        reasons.append(T("Buổi sáng đã có kem chống nắng", "Sunscreen is in the morning routine"))
    elif spf_product is not None:
        spf_name = _disp(spf_product.product)
        reasons.append(T(f"Buổi sáng có {spf_name} (có SPF) thay cho bước chống nắng",
                         f"{spf_name} (with SPF) covers the morning sunscreen step"))
    elif evening_sunscreen is not None:
        # The sunscreen is in the routine, just in the wrong place: the morning has no UV protection.
        name = _disp(evening_sunscreen.product)
        message = T(f"Buổi sáng chưa có kem chống nắng: {name} đang nằm ở buổi tối, nơi nó không có tác dụng. "
                    "Chuyển sang buổi sáng, làm bước cuối cùng.",
                    f"No morning sunscreen: {name} is in the evening, where it does nothing. "
                    "Move it to the morning, as the last step.")
        penalty += 40
        reasons.append(message)
        ctx.issue("danger", "missing_sunscreen", message, "am", [evening_sunscreen.id],
                  fix=Fix(label=T(f"Chuyển {name} sang buổi sáng", f"Move {name} to the morning"), move_to_am=[evening_sunscreen.id]))
    elif photosensitizing:
        miss(40, "danger", "missing_sunscreen",
             T("Routine có retinoid hoặc AHA/BHA (làm da nhạy nắng) nhưng buổi sáng chưa có kem chống nắng.",
               "The routine has a retinoid or AHA/BHA (which make skin sun-sensitive) but no morning sunscreen."), "am")
    else:
        severity = "danger" if {Concern.dark_spots, Concern.aging} & set(profile.concerns) else "warning"
        miss(40, severity, "missing_sunscreen",
             T("Buổi sáng chưa có kem chống nắng, bước quan trọng nhất để bảo vệ da và ngừa thâm.",
               "No morning sunscreen, the most important step to protect skin and prevent dark spots."), "am")

    # A morning moisturizer is optional: cleanser and sunscreen are the morning essentials (many
    # sunscreens moisturize too). The evening moisturizer is still checked below.

    if not am:
        miss(10, "warning", "empty_am",
             T("Buổi sáng chưa có sản phẩm nào; tối thiểu nên rửa mặt nhẹ và thoa kem chống nắng.",
               "No morning products yet; at least rinse or gently cleanse and apply sunscreen."), "am")
    elif not am_cats & cleansing:
        miss(5, "info", "missing_cleanser",
             T("Buổi sáng nên rửa mặt nhẹ bằng nước hoặc sữa rửa mặt dịu nhẹ.",
                   "Rinse your face in the morning with water or a gentle cleanser."), "am")

    if not pm_all:
        miss(25, "warning", "empty_pm", T("Buổi tối chưa có sản phẩm nào; tối thiểu nên làm sạch và dưỡng ẩm.",
                                             "No evening products yet; at least cleanse and moisturize."), "pm")
    else:
        # Every night needs cleansing and moisturizing, whatever else it uses.
        empty = sorted(d for s in ctx.pm_sessions if not s.items for d in s.days)
        no_cleanse = sorted(d for s in ctx.pm_sessions if s.items and not {a.product.category for a in s.items} & cleansing for d in s.days)
        no_moist = [s for s in ctx.pm_sessions if s.items and Category.moisturizer not in {a.product.category for a in s.items}]
        if empty:
            when = schedule.when("pm", empty)
            miss(15, "warning", "empty_night", _cap(T(f"{when} chưa có sản phẩm nào; tối thiểu nên làm sạch và dưỡng ẩm.", f"{when}: no products yet; at least cleanse and moisturize.")), "pm", empty)
        if no_cleanse:
            miss(20, "warning", "missing_cleanser", _cap(T(f"{schedule.when('pm', no_cleanse)} chưa có bước làm sạch.", f"{schedule.when('pm', no_cleanse)}: no cleansing step.")), "pm", no_cleanse)
        if no_moist:
            days = sorted(d for s in no_moist for d in s.days)
            strong_pm = any(a.active_classes & kb.STRONG_ACTIVES for s in no_moist for a in s.items if not a.rinse_off)
            when = _cap(schedule.when("pm", days))
            if strong_pm:
                miss(20, "warning", "missing_moisturizer", T(f"{when} chưa có kem dưỡng ẩm, rất cần khi dùng hoạt chất mạnh.", f"{when}: no moisturizer, which is essential with strong actives."), "pm", days)
            else:
                miss(15, "warning", "missing_moisturizer", T(f"{when} chưa có kem dưỡng ẩm.", f"{when}: no moisturizer."), "pm", days)
        wears_makeup = profile.makeup in (Makeup.daily, Makeup.heavy)
        if wears_makeup and Category.makeup_remover not in pm_cats_any:
            heavy = profile.makeup == Makeup.heavy
            miss(15 if heavy else 10, "warning", "missing_makeup_remover",
                 T("Bạn trang điểm " + ("lớp dày, chống trôi" if heavy else "hằng ngày") + " nhưng buổi tối chưa có tẩy trang. "
                   "Sữa rửa mặt một mình khó làm sạch hết lớp nền và kem chống nắng, dễ gây bít tắc.",
                   ("You wear full or long-wear makeup" if heavy else "You wear makeup daily") + " but the evening has no makeup remover. "
                   "A cleanser alone rarely removes foundation and sunscreen, which can clog pores."), "pm")
        elif profile.makeup == Makeup.sometimes and Category.makeup_remover not in pm_cats_any:
            # Everyday sunscreen comes off with a cleanser; only makeup really needs the extra step.
            message = T("Những hôm trang điểm, nhớ tẩy trang trước khi rửa mặt (làm sạch 2 bước).",
                        "On days you wear makeup, remove it before cleansing (double cleanse).")
            reasons.append(message)
            ctx.issue("info", "double_cleanse", message, "pm")

    long = [s for s in ctx.sessions if len(s.items) > rules.MAX_STEPS_PER_SESSION]
    for s in long:
        miss(5, "info", "too_many_steps",
             _cap(T(f"{s.label} có {len(s.items)} bước; routine quá dài dễ kích ứng và khó duy trì.",
                    f"{s.label}: {len(s.items)} steps; a long routine irritates more and is hard to keep up.")), s.kind, s.days if s.kind == "pm" else None)

    return _criterion("completeness", 100 - penalty, reasons)


def _concerns(ctx: _Ctx) -> CriterionScore:
    concerns = ctx.profile.concerns
    if not concerns:
        return _criterion("concerns", 100, [T("Bạn chưa chọn mối lo nào", "You have not picked any concerns")])
    credits, reasons = [], []
    for concern in concerns:
        wanted = set(kb.CONCERN_ACTIVES[concern])
        best, best_product, best_actives = 0.0, None, set()
        for a in ctx.analyses.values():
            hit = a.active_classes & wanted
            if not hit:
                continue
            credit = 0.5 if a.rinse_off else 1.0
            if credit > best:
                best, best_product, best_actives = credit, a, hit
        credits.append(best)
        name = L.CONCERN[concern]
        if best_product is None:
            hints = ", ".join(L.ACTIVE[c] for c in kb.CONCERN_ACTIVES[concern][:3])
            message = T(f"{name}: chưa có hoạt chất phù hợp. Gợi ý: {hints}.", f"{name}: no suitable active yet. Try: {hints}.")
            reasons.append(message)
            ctx.issue("info", "concern_uncovered", message)
        else:
            actives = ", ".join(L.ACTIVE[c] for c in sorted(best_actives, key=lambda c: c.value))
            suffix = T(" (sản phẩm rửa trôi, tác dụng hạn chế)", " (rinse-off, limited effect)") if best < 1 else ""
            reasons.append(T(f"{name}: có {actives} trong {_disp(best_product.product)}{suffix}",
                             f"{name}: {actives} in {_disp(best_product.product)}{suffix}"))
    return _criterion("concerns", 100 * sum(credits) / len(credits), reasons)


def _longest_in_order(items: list[ProductAnalysis], rank: Callable[[ProductAnalysis], int]) -> set[int]:
    """Indexes of the largest set of steps already in layering order; the rest are out of place.

    Moving the fewest steps is the clearest advice: a cleanser put last is one mistake, not
    "the moisturizer and the sunscreen both come before the cleanser".
    """
    n = len(items)
    best = [1] * n
    prev = [-1] * n
    for i in range(n):
        for j in range(i):
            if rank(items[j]) <= rank(items[i]) and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    if not n:
        return set()
    # On a tie keep the steps that end later: with "cleanser, sunscreen, moisturizer" the sunscreen
    # is the one out of place (it belongs last), not the moisturizer.
    i = max(range(n), key=lambda k: (best[k], k))
    keep = set()
    while i != -1:
        keep.add(i)
        i = prev[i]
    return keep


def _structure(ctx: _Ctx) -> CriterionScore:
    findings = _Findings(ctx)

    for session in ctx.sessions:
        # A step in the wrong session is reported as such below; its place in the order there is moot.
        items = [a for a in session.items if not _misplaced(a, session.kind)]
        # layering order: report each step that is out of place once, saying where it belongs
        rank = lambda x: rules.CATEGORY_RANK[x.product.category]
        keep = _longest_in_order(items, rank)
        for i, a in enumerate(items):
            if i in keep:
                continue
            ordered = [items[k] for k in sorted(keep)]
            before = [b for b in ordered if rank(b) <= rank(a)]
            after = [b for b in ordered if rank(b) > rank(a)]
            if a.product.category == Category.sunscreen:
                text = lambda when: _cap(T(f"{when}: kem chống nắng nên là bước cuối cùng.", f"{when}: sunscreen should be the last step."))
            elif not before and after:
                text = lambda when, a=a, nxt=after[0]: _cap(
                    f"{when}: {_disp(a.product)} ({L.CATEGORY[a.product.category].lower()}) "
                    + T("nên là bước đầu tiên, trước", "should be the first step, before") + f" {_disp(nxt.product)}."
                )
            else:
                text = lambda when, a=a, prev=before[-1]: _cap(
                    f"{when}: {_disp(a.product)} ({L.CATEGORY[a.product.category].lower()}) "
                    + T("nên dùng ngay sau", "should go right after") + f" {_disp(prev.product)} ({L.CATEGORY[prev.product.category].lower()})."
                )
            findings.add(("order", session.kind, a.id), session, severity="warning", code="order",
                         ids=[a.id], penalty=rules.ORDER_PENALTY, text=text)
            ctx.penalize(a.id, rules.ORDER_PENALTY, T("Đặt sai thứ tự trong routine", "Out of order in the routine"))

        # timing
        for a in _unique(session.items):
            if session.kind == "am" and A.retinoid in a.actives and not a.rinse_off:
                f = findings.add(("retinoid_am", a.id), session, severity="warning", code="retinoid_am", ids=[a.id], penalty=20,
                                 text=lambda when, a=a: T(f"{_disp(a.product)} chứa retinoid, nên dùng buổi tối vì retinoid kém bền dưới ánh nắng.",
                                                         f"{_disp(a.product)} contains a retinoid; use it at night because retinoids break down in sunlight."))
                f.fix = Fix(label=_move_label(a), move_to_pm=[a.id])
                ctx.penalize(a.id, 20, T("Nên dùng buổi tối thay vì buổi sáng", "Better used at night than in the morning"))
            if session.kind == "am" and A.aha in a.actives and not a.rinse_off:
                # AHA raises sunburn risk for days (it carries a sunburn warning in the US); it belongs
                # in the evening. Peels are handled more strictly in _peels.
                if a.peel:
                    continue
                f = findings.add(("aha_am", a.id), session, severity="warning", code="aha_am", ids=[a.id], penalty=AHA_AM_PENALTY,
                                 text=lambda when, a=a: T(f"{_disp(a.product)} chứa AHA; dùng buổi sáng làm da nhạy nắng hơn. Nên chuyển sang buổi tối.",
                                                         f"{_disp(a.product)} contains AHA; in the morning it makes skin more sun-sensitive. Move it to the evening."))
                f.fix = Fix(label=_move_label(a), move_to_pm=[a.id])
                ctx.penalize(a.id, AHA_AM_PENALTY, T("AHA buổi sáng làm da nhạy nắng hơn", "AHA in the morning increases sun sensitivity"))
            if _misplaced(a, session.kind):
                rule = rules.SESSION_RULES[a.product.category]
                f = findings.add(("session_rule", a.id), session, severity=rule.severity, code=rule.code, ids=[a.id],
                                 penalty=rule.penalty,
                                 text=lambda when, a=a, rule=rule: rule.message.format(name=_disp(a.product)))
                f.fix = _session_fix(ctx, a, rule.belongs)
                ctx.penalize(a.id, rule.product_penalty,
                             T("Dùng sai buổi: chỉ nên dùng buổi sáng", "Wrong session: morning only") if rule.belongs == "am"
                             else T("Dùng sai buổi: chỉ nên dùng buổi tối", "Wrong session: evening only"))

        # redundant categories
        by_category: dict[Category, list[ProductAnalysis]] = defaultdict(list)
        for a in items:
            by_category[a.product.category].append(a)
        for category, group in by_category.items():
            if category not in rules.SINGLE_PER_SESSION or len(group) < 2:
                continue
            findings.add(("duplicate_category", session.kind, category, tuple(a.id for a in group)), session,
                         severity="warning", code="duplicate_category", ids=[a.id for a in group],
                         penalty=rules.DUPLICATE_CATEGORY_PENALTY,
                         text=lambda when, n=len(group), category=category: _cap(T(
                             f"{when} có {n} sản phẩm loại {L.CATEGORY[category].lower()}; thường chỉ cần một.",
                             f"{when}: {n} products of type {L.CATEGORY[category].lower()}; one is usually enough.")))
            for a in group[1:]:
                ctx.penalize(a.id, rules.DUPLICATE_CATEGORY_PENALTY,
                             T(f"Trùng loại {L.CATEGORY[category].lower()} trong {session.label}",
                               f"Duplicate {L.CATEGORY[category].lower()} ({session.label})"))

    penalty, reasons = findings.emit()
    if not reasons:
        reasons.append(T("Thứ tự các bước hợp lý", "Steps are in a sensible order"))
    return _criterion("structure", 100 - penalty, reasons)


def _budget(ctx: _Ctx, total_cost: int) -> CriterionScore:
    budget = ctx.profile.budget_vnd
    unpriced = [_disp(a.product) for a in ctx.analyses.values() if a.product.price_vnd is None]
    note = [T("Chưa có giá: ", "No price yet: ") + ", ".join(unpriced)] if unpriced else []
    if not budget:
        return _criterion("budget", 100, [T(f"Tổng chi phí khoảng {_vnd(total_cost)}. Bạn chưa đặt ngân sách.", f"Total cost about {_vnd(total_cost)}. You have not set a budget.")] + note)
    if total_cost <= budget:
        return _criterion("budget", 100, [T(f"Tổng {_vnd(total_cost)}, trong ngân sách {_vnd(budget)}", f"Total {_vnd(total_cost)}, within your {_vnd(budget)} budget")] + note)
    over = total_cost - budget
    message = T(f"Tổng chi phí {_vnd(total_cost)}, vượt ngân sách {_vnd(over)}.", f"Total cost {_vnd(total_cost)}, {_vnd(over)} over budget.")
    ctx.issue("warning", "over_budget", message)
    return _criterion("budget", 100 - over / budget * 100, [message] + note)


def _criterion(key: str, value: float, reasons: list[str]) -> CriterionScore:
    return CriterionScore(
        key=key, label=ROUTINE_LABELS[key], score=_clamp(value), weight=ROUTINE_WEIGHTS[key], reasons=reasons
    )


# ---------------------------------------------------------------- per-product score


def _product_score(ctx: _Ctx, pid: str) -> ProductScore:
    a = ctx.analyses[pid]
    profile = ctx.profile
    sessions = [s for s in ("am", "pm") if pid in getattr(ctx.routine, s)]
    fit, notes = ctx.fits[pid]
    criteria = [CriterionScore(key="fit", label=T("Độ hợp da", "Skin fit"), score=fit, weight=PRODUCT_WEIGHTS["fit"],
                               reasons=[r for _, r in notes] or [T("Không có điểm đáng lưu ý", "Nothing worth noting")])]

    penalties = ctx.product_penalties.get(pid, [])
    criteria.append(CriterionScore(
        key="compatibility", label=T("Tương thích với routine", "Fits the routine"),
        score=_clamp(100 - sum(p for p, _ in penalties)), weight=PRODUCT_WEIGHTS["compatibility"],
        reasons=[m for _, m in penalties] or [T("Không xung đột với các bước khác", "No conflicts with other steps")],
    ))

    if profile.concerns and a.product.category in FUNCTIONAL_CATEGORIES:
        matched = concerns_addressed(a, profile.concerns)
        criteria.append(CriterionScore(
            key="concerns", label=T("Đáp ứng mối lo", "Concerns covered"),
            score=_clamp(100 * len(matched) / len(profile.concerns)), weight=PRODUCT_WEIGHTS["concerns"],
            reasons=[T("Hỗ trợ: ", "Helps with: ") + ", ".join(L.CONCERN[c] for c in matched)] if matched
            else [T("Không nhắm vào mối lo nào bạn đã chọn", "Does not target any concern you picked")],
        ))

    price = a.product.price_vnd
    if profile.budget_vnd and price is not None:
        share = price / profile.budget_vnd
        value = 100 if share <= 0.35 else max(40, 100 - (share - 0.35) / 0.65 * 60)
        criteria.append(CriterionScore(
            key="value", label=T("Giá so với ngân sách", "Price vs budget"), score=_clamp(value), weight=PRODUCT_WEIGHTS["value"],
            reasons=[T(f"{_vnd(price)}, chiếm {share:.0%} ngân sách", f"{_vnd(price)}, {share:.0%} of your budget")],
        ))

    weight_sum = sum(c.weight for c in criteria)
    total = sum(c.score * c.weight for c in criteria) / weight_sum
    return ProductScore(product_id=pid, sessions=sessions, total=_clamp(total), criteria=criteria)


# ---------------------------------------------------------------- entry point


def _build_sessions(routine: Routine, analyses: dict[str, ProductAnalysis]) -> list[_Session]:
    """The morning, then one session per group of evenings that use exactly the same products."""
    sessions = [_Session("am", list(ALL_DAYS), [analyses[p] for p in routine.am])]
    groups: dict[tuple[str, ...], list[int]] = {}
    for day in ALL_DAYS:
        groups.setdefault(tuple(routine.night(day)), []).append(day)
    for ids, days in groups.items():
        sessions.append(_Session("pm", days, [analyses[p] for p in ids]))
    return sessions


def score(profile: Profile, routine: Routine, products: Mapping[str, Product]) -> ScoreResult:
    ids = list(dict.fromkeys(routine.am + routine.pm))
    missing = [pid for pid in ids if pid not in products]
    if missing:
        raise UnknownProductsError(missing)

    if not ids:
        return ScoreResult(
            total=0, grade=T("Chưa có sản phẩm", "No products yet"), criteria=[], products=[], total_cost_vnd=0,
            issues=[Issue(severity="info", code="empty",
                          message=T("Thêm sản phẩm vào buổi sáng hoặc buổi tối để bắt đầu chấm điểm.",
                                    "Add products to the morning or evening to start scoring."))],
        )

    analyses = {pid: analyze(products[pid]) for pid in ids}
    ctx = _Ctx(
        profile=profile,
        routine=routine,
        analyses=analyses,
        sessions=_build_sessions(routine, analyses),
        fits={pid: fit_details(a, profile) for pid, a in analyses.items()},
    )
    total_cost = sum(a.product.price_vnd or 0 for a in analyses.values())

    criteria = [
        _skin_fit(ctx),
        _irritation(ctx),
        _conflicts(ctx),
        _completeness(ctx),
        _concerns(ctx),
        _structure(ctx),
        _budget(ctx, total_cost),
    ]
    raw = sum(c.score * c.weight for c in criteria)
    budget = profile.budget_vnd
    far_over = bool(budget) and total_cost > budget * (1 + OVER_BUDGET_CAP_SHARE)
    severities = {i.severity for i in ctx.issues if i.code not in UNCAPPED_WARNINGS or far_over}
    if "danger" in severities:
        raw = _compress(raw, DANGER_BAND)
    elif "warning" in severities:
        raw = _compress(raw, WARNING_BAND)
    total = _clamp(raw)

    severity_order = {"danger": 0, "warning": 1, "info": 2}
    issues = sorted(ctx.issues, key=lambda i: severity_order[i.severity])

    return ScoreResult(
        total=total,
        grade=grade(total),
        criteria=criteria,
        issues=issues,
        products=[_product_score(ctx, pid) for pid in ids],
        total_cost_vnd=total_cost,
    )
