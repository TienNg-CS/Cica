"""Weekly evening schedule (skin cycling): which products are used on which nights,
and suggestions for spreading strong actives over the week."""

from ..i18n import T
from ..labels import day
from ..models import ALL_DAYS, Experience, Profile, Sensitivity
from ..models import ActiveClass as A

# Actives that make a night an "active night" in skin cycling.
NIGHT_ACTIVES = {A.retinoid, A.aha, A.bha, A.benzoyl_peroxide}
EXFOLIANTS = {A.aha, A.bha}

# Active nights per week that suit the profile, before the sensitivity offset.
ACTIVE_NIGHTS = {Experience.beginner: 3, Experience.intermediate: 5, Experience.advanced: 7}
SENSITIVITY_NIGHTS_OFFSET = {Sensitivity.low: 0, Sensitivity.medium: 1, Sensitivity.high: 2}

# Which nights to use when a week has N active nights. Mirrors the classic 4-night cycle
# (exfoliate, retinoid, recover, recover): T2 + T6 one active, T3 + T7 another.
CYCLE_PATTERNS: dict[int, list[int]] = {
    1: [0],
    2: [0, 3],
    3: [0, 2, 4],
    4: [0, 1, 4, 5],
    5: [0, 1, 2, 4, 5],
    6: [0, 1, 2, 3, 4, 5],
    7: list(ALL_DAYS),
}


def days_text(days: list[int] | set[int]) -> str:
    return ", ".join(day(d) for d in sorted(days))


def when(kind: str, days: list[int] | set[int]) -> str:
    """'buổi sáng', 'buổi tối' (every night) or 'tối T2, T4'; in English 'morning',
    'every evening' or 'evenings Mon, Wed'."""
    if kind == "am":
        return T("buổi sáng", "morning")
    if not days or len(set(days)) == 7:
        return T("buổi tối", "every evening")
    return T("tối ", "evenings ") + days_text(days)


def allowed_active_nights(profile: Profile) -> int:
    return max(2, ACTIVE_NIGHTS[profile.experience] - SENSITIVITY_NIGHTS_OFFSET[profile.sensitivity])


def split_days(a_days: list[int], b_days: list[int]) -> tuple[list[int], list[int]]:
    """New nights for two conflicting products so that they never meet.

    `a` is the product that keeps its nights where possible.
    """
    a, b = set(a_days), set(b_days)
    if not a & b:
        return sorted(a), sorted(b)
    if len(a) == 7 and len(b) == 7:
        # Alternate, with Sunday as a recovery night.
        return [0, 2, 4], [1, 3, 5]
    if b - a:
        return sorted(a), sorted(b - a)
    if a - b:
        return sorted(a - b), sorted(b)
    # Same nights for both: alternate within them.
    shared = sorted(a)
    if len(shared) == 1:
        day = shared[0]
        return [day], [(day + 1) % 7]
    return shared[0::2], shared[1::2]


def cycling_plan(product_ids: list[str], nights: int) -> dict[str, list[int]]:
    """Spread strong-active products over `nights` active nights, one product per night."""
    pattern = CYCLE_PATTERNS[max(1, min(7, nights))]
    plan: dict[str, list[int]] = {pid: [] for pid in product_ids}
    for i, day in enumerate(pattern):
        plan[product_ids[i % len(product_ids)]].append(day)
    return plan
