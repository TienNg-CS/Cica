"""Deterministic routine scoring.

`score(profile, routine, products)` is a pure function: the same inputs always
give the same result, and changing any product or any profile field simply
means calling it again. No database, network or LLM access happens here.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, field

from .. import labels as L
from ..models import (
    Category,
    Concern,
    CriterionScore,
    Experience,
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
from ..models import ActiveClass as A
from . import kb, rules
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
ROUTINE_LABELS = {
    "skin_fit": "Độ hợp da",
    "irritation": "Mức kích ứng",
    "conflicts": "Xung đột hoạt chất",
    "completeness": "Độ đầy đủ các bước",
    "concerns": "Đáp ứng mối lo",
    "structure": "Thứ tự & cấu trúc",
    "budget": "Ngân sách",
}
# Issues pull the total into a band instead of hard-capping it, so the score still moves
# with every change: a routine with a "danger" issue lands in 50-69 ("Cần điều chỉnh" at best),
# one with a warning in 70-84 ("Khá ổn" at best). Being over budget doesn't trigger this:
# it is a preference and already has its own criterion.
DANGER_BAND = (50, 69)
WARNING_BAND = (70, 84)
UNCAPPED_WARNINGS = {"over_budget"}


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


class UnknownProductsError(ValueError):
    def __init__(self, ids: list[str]):
        self.ids = ids
        super().__init__(f"Unknown product ids: {', '.join(ids)}")


@dataclass
class _Ctx:
    profile: Profile
    routine: Routine
    analyses: dict[str, ProductAnalysis]
    sessions: dict[str, list[ProductAnalysis]]
    fits: dict[str, tuple[int, list[tuple[int, str]]]]
    issues: list[Issue] = field(default_factory=list)
    # product id -> list of (penalty, message) from rules that involve it
    product_penalties: dict[str, list[tuple[int, str]]] = field(default_factory=lambda: defaultdict(list))

    def issue(self, severity: str, code: str, message: str, session: str | None = None, ids: list[str] | None = None):
        self.issues.append(Issue(severity=severity, code=code, message=message, session=session, product_ids=ids or []))

    def penalize(self, pid: str, points: int, message: str):
        if (points, message) not in self.product_penalties[pid]:
            self.product_penalties[pid].append((points, message))


# ---------------------------------------------------------------- helpers


def _clamp(value: float) -> int:
    return int(max(0, min(100, round(value))))


def _vnd(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def _session_label(session: str) -> str:
    return L.SESSION[session]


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
        return "Rất phù hợp"
    if total >= 70:
        return "Khá ổn"
    if total >= 50:
        return "Cần điều chỉnh"
    return "Chưa phù hợp"


# ---------------------------------------------------------------- product fit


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

    if p.texture:
        table = TEXTURE_FIT_RINSE_OFF if a.rinse_off else TEXTURE_FIT_LEAVE_ON
        delta = table[st].get(p.texture, 0)
        texture_label = L.TEXTURE[p.texture].lower()
        if delta > 0:
            add(delta, f"Kết cấu {texture_label} hợp {skin_label}")
        elif delta < 0:
            add(delta, f"Kết cấu {texture_label} có thể không hợp {skin_label}")

    if p.skin_types:
        if st in p.skin_types:
            add(10, f"Nhà sản xuất khuyên dùng cho {skin_label}")
        else:
            add(-10, f"Nhà sản xuất không hướng sản phẩm này tới {skin_label}")

    if a.comedogenic and (st in (SkinType.oily, SkinType.combination) or Concern.acne in profile.concerns):
        add(-15, f"Có thành phần dễ gây bít tắc ({', '.join(a.comedogenic[:2])})")

    if a.fragrance:
        if profile.avoid_fragrance:
            add(-25, "Có hương liệu, trong khi bạn muốn tránh hương liệu")
        elif sens == Sensitivity.high:
            add(-20, "Có hương liệu, dễ kích ứng da rất nhạy cảm")
        elif sens == Sensitivity.medium:
            add(-8, "Có hương liệu, nên thử trước nếu da hơi nhạy cảm")
    elif a.fragrance_allergens and (sens == Sensitivity.high or profile.avoid_fragrance):
        add(-5, "Có thành phần tạo mùi dễ gây dị ứng (" + ", ".join(a.fragrance_allergens[:2]) + ")")

    if a.essential_oils and sens != Sensitivity.low:
        add(-15 if sens == Sensitivity.high else -8, "Có tinh dầu, dễ kích ứng da nhạy cảm")

    if a.drying_alcohol and (st == SkinType.dry or sens == Sensitivity.high):
        add(-15, "Có cồn khô ở vị trí cao trong bảng thành phần, dễ làm da khô hoặc kích ứng")

    if a.harsh_surfactants and (st == SkinType.dry or sens != Sensitivity.low):
        add(-15, "Có chất tẩy rửa mạnh (SLS), dễ làm khô da")

    strength = 0 if a.rinse_off else max(a.actives.values(), default=0)
    if strength >= 3:
        if profile.experience == Experience.beginner:
            add(-10, "Hoạt chất mạnh; người mới nên bắt đầu vài lần mỗi tuần")
        if sens == Sensitivity.high:
            add(-10, "Hoạt chất mạnh, cần thận trọng với da rất nhạy cảm")

    # Rinse-off products barely stay on the skin, so they don't earn the concern bonus.
    matched = [] if a.rinse_off else concerns_addressed(a, profile.concerns)
    if matched:
        add(min(15, 5 * len(matched)), "Hỗ trợ: " + ", ".join(L.CONCERN[c] for c in matched))

    return _clamp(80 + sum(d for d, _ in notes)), notes


def product_fit(a: ProductAnalysis, profile: Profile) -> tuple[int, list[str]]:
    value, notes = fit_details(a, profile)
    return value, [reason for _, reason in notes]


# ---------------------------------------------------------------- routine criteria


def _skin_fit(ctx: _Ctx) -> CriterionScore:
    fits = ctx.fits
    value = sum(s for s, _ in fits.values()) / len(fits)
    reasons = []
    for pid, (s, notes) in sorted(fits.items(), key=lambda kv: kv[1][0]):
        if s < 70:
            drawbacks = [r[:1].lower() + r[1:] for d, r in sorted(notes) if d < 0]
            detail = "; ".join(drawbacks[:2]) or "chưa thật sự phù hợp"
            reasons.append(f"{ctx.analyses[pid].product.name}: {detail}")
    if not reasons:
        reasons.append("Các sản phẩm đều khá hợp với làn da của bạn")
    return _criterion("skin_fit", value, reasons[:4])


def _irritation(ctx: _Ctx) -> CriterionScore:
    profile = ctx.profile
    tolerance = max(1, IRRITATION_TOLERANCE[profile.experience] - SENSITIVITY_OFFSET[profile.sensitivity])
    scores, reasons = [], []
    for session, items in ctx.sessions.items():
        items = _unique(items)
        if not items:
            continue
        load = sum(a.irritation_load() for a in items)
        label = _cap(_session_label(session))
        reasons.append(f"{label}: mức kích ứng {load:g} / ngưỡng {tolerance} của bạn".replace(".", ","))
        if load <= tolerance:
            scores.append(100)
            continue
        scores.append(_clamp(100 - 15 * (load - tolerance)))
        heavy = [a for a in items if a.irritation_load() >= 1]
        names = ", ".join(a.product.name for a in heavy)
        ctx.issue(
            "danger" if load - tolerance >= 3 else "warning",
            "irritation_overload",
            f"{label} có nhiều thành phần dễ kích ứng ({names}). "
            "Với làn da của bạn, nên bớt một sản phẩm hoặc dùng xen kẽ các ngày.",
            session,
            [a.id for a in heavy],
        )
    return _criterion("irritation", min(scores), reasons)


def _conflicts(ctx: _Ctx) -> CriterionScore:
    penalty = 0
    reasons: list[str] = []
    for session, items in ctx.sessions.items():
        leave_on = [a for a in _unique(items) if not a.rinse_off]
        for i, a in enumerate(leave_on):
            for b in leave_on[i + 1 :]:
                for rule in rules.CONFLICT_RULES:
                    if rule.matches(a.active_classes, b.active_classes):
                        penalty += rule.penalty
                        message = f"{_cap(_session_label(session))}: {a.product.name} + {b.product.name}. {rule.message}"
                        ctx.issue(rule.severity, rule.code, message, session, [a.id, b.id])
                        ctx.penalize(a.id, rule.penalty, f"Xung đột với {b.product.name} ({_session_label(session)})")
                        ctx.penalize(b.id, rule.penalty, f"Xung đột với {a.product.name} ({_session_label(session)})")
                        reasons.append(message)
        for cls in sorted(kb.STRONG_ACTIVES, key=lambda c: c.value):
            holders = [a for a in leave_on if cls in a.actives]
            if len(holders) < 2:
                continue
            penalty += rules.DUPLICATE_ACTIVE_PENALTY
            message = (
                f"{_cap(_session_label(session))} có {len(holders)} sản phẩm cùng chứa {L.ACTIVE[cls]}: "
                "dư thừa và dễ kích ứng."
            )
            ctx.issue("warning", "duplicate_active", message, session, [a.id for a in holders])
            for a in holders:
                ctx.penalize(a.id, rules.DUPLICATE_ACTIVE_PENALTY, f"Trùng {L.ACTIVE[cls]} với sản phẩm khác cùng buổi")
            reasons.append(message)
    if not reasons:
        reasons.append("Không phát hiện xung đột hoạt chất")
    return _criterion("conflicts", 100 - penalty, reasons)


def _completeness(ctx: _Ctx) -> CriterionScore:
    profile = ctx.profile
    am = ctx.sessions["am"]
    pm = ctx.sessions["pm"]
    am_cats = {a.product.category for a in am}
    pm_cats = {a.product.category for a in pm}
    cleansing = {Category.cleanser, Category.makeup_remover}
    penalty = 0
    reasons: list[str] = []

    def miss(points: int, severity: str, code: str, message: str, session: str):
        nonlocal penalty
        penalty += points
        reasons.append(message)
        ctx.issue(severity, code, message, session)

    photosensitizing = any(
        a.active_classes & kb.PHOTOSENSITIZING for a in ctx.analyses.values() if not a.rinse_off
    )
    if Category.sunscreen in am_cats:
        reasons.append("Buổi sáng đã có kem chống nắng")
    elif photosensitizing:
        miss(40, "danger", "missing_sunscreen",
             "Routine có retinoid hoặc AHA/BHA (làm da nhạy nắng) nhưng buổi sáng chưa có kem chống nắng.", "am")
    else:
        severity = "danger" if {Concern.dark_spots, Concern.aging} & set(profile.concerns) else "warning"
        miss(40, severity, "missing_sunscreen",
             "Buổi sáng chưa có kem chống nắng, bước quan trọng nhất để bảo vệ da và ngừa thâm.", "am")

    if Category.moisturizer not in am_cats:
        if profile.skin_type == SkinType.oily:
            miss(5, "info", "missing_moisturizer",
                 "Buổi sáng chưa có kem dưỡng. Da dầu có thể bỏ bước này nếu kem chống nắng đủ ẩm.", "am")
        else:
            miss(10, "warning", "missing_moisturizer", "Buổi sáng chưa có kem dưỡng ẩm.", "am")

    if am and not am_cats & cleansing:
        miss(5, "info", "missing_cleanser",
             "Buổi sáng nên rửa mặt nhẹ bằng nước hoặc sữa rửa mặt dịu nhẹ.", "am")

    if not pm:
        miss(25, "warning", "empty_pm", "Buổi tối chưa có sản phẩm nào; tối thiểu nên làm sạch và dưỡng ẩm.", "pm")
    else:
        if not pm_cats & cleansing:
            miss(20, "warning", "missing_cleanser", "Buổi tối chưa có bước làm sạch.", "pm")
        if Category.moisturizer not in pm_cats:
            strong_pm = any(
                a.active_classes & kb.STRONG_ACTIVES for a in pm if not a.rinse_off
            )
            if strong_pm:
                miss(20, "warning", "missing_moisturizer",
                     "Buổi tối chưa có kem dưỡng ẩm, rất cần khi dùng hoạt chất mạnh.", "pm")
            else:
                miss(15, "warning", "missing_moisturizer", "Buổi tối chưa có kem dưỡng ẩm.", "pm")
        if Category.sunscreen in am_cats and Category.cleanser in pm_cats and Category.makeup_remover not in pm_cats:
            message = "Nếu dùng kem chống nắng hoặc trang điểm, nên tẩy trang trước khi rửa mặt (làm sạch 2 bước)."
            reasons.append(message)
            ctx.issue("info", "double_cleanse", message, "pm")

    for session, items in ctx.sessions.items():
        if len(items) > rules.MAX_STEPS_PER_SESSION:
            miss(5, "info", "too_many_steps",
                 f"{_cap(_session_label(session))} có {len(items)} bước; routine quá dài dễ kích ứng và khó duy trì.",
                 session)

    return _criterion("completeness", 100 - penalty, reasons)


def _concerns(ctx: _Ctx) -> CriterionScore:
    concerns = ctx.profile.concerns
    if not concerns:
        return _criterion("concerns", 100, ["Bạn chưa chọn mối lo nào"])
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
            message = f"{name}: chưa có hoạt chất phù hợp. Gợi ý: {hints}."
            reasons.append(message)
            ctx.issue("info", "concern_uncovered", message)
        else:
            actives = ", ".join(L.ACTIVE[c] for c in sorted(best_actives, key=lambda c: c.value))
            suffix = " (sản phẩm rửa trôi, tác dụng hạn chế)" if best < 1 else ""
            reasons.append(f"{name}: có {actives} trong {best_product.product.name}{suffix}")
    return _criterion("concerns", 100 * sum(credits) / len(credits), reasons)


def _structure(ctx: _Ctx) -> CriterionScore:
    penalty = 0
    reasons: list[str] = []

    def flag(points: int, severity: str, code: str, message: str, session: str, ids: list[str]):
        nonlocal penalty
        penalty += points
        if message not in reasons:
            reasons.append(message)
        ctx.issue(severity, code, message, session, ids)

    for session, items in ctx.sessions.items():
        label = _cap(_session_label(session))
        # layering order
        for i, a in enumerate(items):
            for b in items[i + 1 :]:
                if rules.CATEGORY_RANK[a.product.category] > rules.CATEGORY_RANK[b.product.category]:
                    if a.product.category == Category.sunscreen:
                        message = f"{label}: kem chống nắng nên là bước cuối cùng."
                    else:
                        message = (
                            f"{label}: {b.product.name} ({L.CATEGORY[b.product.category].lower()}) "
                            f"nên dùng trước {a.product.name} ({L.CATEGORY[a.product.category].lower()})."
                        )
                    flag(rules.ORDER_PENALTY, "warning", "order", message, session, [a.id, b.id])

        # timing
        for a in _unique(items):
            if session == "am" and A.retinoid in a.actives and not a.rinse_off:
                message = f"{a.product.name} chứa retinoid, nên dùng buổi tối vì retinoid kém bền dưới ánh nắng."
                flag(20, "warning", "retinoid_am", message, session, [a.id])
                ctx.penalize(a.id, 20, "Nên dùng buổi tối thay vì buổi sáng")
            if session == "am" and A.aha in a.actives and not a.rinse_off:
                message = f"{a.product.name} chứa AHA; dùng buổi sáng làm da nhạy nắng hơn, nhớ chống nắng kỹ."
                flag(5, "info", "aha_am", message, session, [a.id])
                ctx.penalize(a.id, 5, "AHA buổi sáng làm da nhạy nắng hơn")
            if session == "pm" and a.product.category == Category.sunscreen:
                message = "Không cần kem chống nắng vào buổi tối."
                flag(5, "info", "sunscreen_pm", message, session, [a.id])
                ctx.penalize(a.id, 10, "Không cần dùng buổi tối")

        # redundant categories
        by_category: dict[Category, list[ProductAnalysis]] = defaultdict(list)
        for a in items:
            by_category[a.product.category].append(a)
        for category, group in by_category.items():
            if category not in rules.SINGLE_PER_SESSION or len(group) < 2:
                continue
            message = f"{label} có {len(group)} sản phẩm loại {L.CATEGORY[category].lower()}; thường chỉ cần một."
            flag(rules.DUPLICATE_CATEGORY_PENALTY, "warning", "duplicate_category", message, session,
                 [a.id for a in group])
            for a in group[1:]:
                ctx.penalize(a.id, rules.DUPLICATE_CATEGORY_PENALTY, f"Trùng loại {L.CATEGORY[category].lower()} trong {_session_label(session)}")

    if not reasons:
        reasons.append("Thứ tự các bước hợp lý")
    return _criterion("structure", 100 - penalty, reasons)


def _budget(ctx: _Ctx, total_cost: int) -> CriterionScore:
    budget = ctx.profile.budget_vnd
    unpriced = [a.product.name for a in ctx.analyses.values() if a.product.price_vnd is None]
    note = [f"Chưa có giá: {', '.join(unpriced)}"] if unpriced else []
    if not budget:
        return _criterion("budget", 100, [f"Tổng chi phí khoảng {_vnd(total_cost)}. Bạn chưa đặt ngân sách."] + note)
    if total_cost <= budget:
        return _criterion("budget", 100, [f"Tổng {_vnd(total_cost)}, trong ngân sách {_vnd(budget)}"] + note)
    over = total_cost - budget
    message = f"Tổng chi phí {_vnd(total_cost)}, vượt ngân sách {_vnd(over)}."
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
    criteria = [CriterionScore(key="fit", label="Độ hợp da", score=fit, weight=PRODUCT_WEIGHTS["fit"],
                               reasons=[r for _, r in notes] or ["Không có điểm đáng lưu ý"])]

    penalties = ctx.product_penalties.get(pid, [])
    criteria.append(CriterionScore(
        key="compatibility", label="Tương thích với routine",
        score=_clamp(100 - sum(p for p, _ in penalties)), weight=PRODUCT_WEIGHTS["compatibility"],
        reasons=[m for _, m in penalties] or ["Không xung đột với các bước khác"],
    ))

    if profile.concerns and a.product.category in FUNCTIONAL_CATEGORIES:
        matched = concerns_addressed(a, profile.concerns)
        criteria.append(CriterionScore(
            key="concerns", label="Đáp ứng mối lo",
            score=_clamp(100 * len(matched) / len(profile.concerns)), weight=PRODUCT_WEIGHTS["concerns"],
            reasons=["Hỗ trợ: " + ", ".join(L.CONCERN[c] for c in matched)] if matched
            else ["Không nhắm vào mối lo nào bạn đã chọn"],
        ))

    price = a.product.price_vnd
    if profile.budget_vnd and price is not None:
        share = price / profile.budget_vnd
        value = 100 if share <= 0.35 else max(40, 100 - (share - 0.35) / 0.65 * 60)
        criteria.append(CriterionScore(
            key="value", label="Giá so với ngân sách", score=_clamp(value), weight=PRODUCT_WEIGHTS["value"],
            reasons=[f"{_vnd(price)}, chiếm {share:.0%} ngân sách"],
        ))

    weight_sum = sum(c.weight for c in criteria)
    total = sum(c.score * c.weight for c in criteria) / weight_sum
    return ProductScore(product_id=pid, sessions=sessions, total=_clamp(total), criteria=criteria)


# ---------------------------------------------------------------- entry point


def score(profile: Profile, routine: Routine, products: Mapping[str, Product]) -> ScoreResult:
    ids = list(dict.fromkeys(routine.am + routine.pm))
    missing = [pid for pid in ids if pid not in products]
    if missing:
        raise UnknownProductsError(missing)

    if not ids:
        return ScoreResult(
            total=0, grade="Chưa có sản phẩm", criteria=[], products=[], total_cost_vnd=0,
            issues=[Issue(severity="info", code="empty",
                          message="Thêm sản phẩm vào buổi sáng hoặc buổi tối để bắt đầu chấm điểm.")],
        )

    analyses = {pid: analyze(products[pid]) for pid in ids}
    ctx = _Ctx(
        profile=profile,
        routine=routine,
        analyses=analyses,
        sessions={"am": [analyses[p] for p in routine.am], "pm": [analyses[p] for p in routine.pm]},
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
    severities = {i.severity for i in ctx.issues if i.code not in UNCAPPED_WARNINGS}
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
