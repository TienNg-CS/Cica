"""Routine rules: active conflicts, layering order, timing.

Conflict rules are read from the AI advisor's interaction matrix (see below).
"""

import re
from dataclasses import dataclass

from ..i18n import T
from ..models import ActiveClass as A
from ..models import Category
from . import table


@dataclass(frozen=True)
class ConflictRule:
    left: frozenset[A]
    right: frozenset[A]
    severity: str  # "danger" | "warning"
    penalty: int
    code: str
    message_vi: str
    message_en: str

    @property
    def message(self) -> str:
        return T(self.message_vi, self.message_en)

    def matches(self, a: set[A], b: set[A]) -> bool:
        return bool((a & self.left and b & self.right) or (a & self.right and b & self.left))


# The conflict rules come straight from the AI advisor's 55x55 interaction matrix
# (app/ai/data/chi_tiet_cap_tuong_tac_fixed.csv), read through the one table-id -> class mapping
# (table.py). Builder and AI therefore judge pairs from the same source: edit the CSV, not this file.
LEVEL_AVOID = "X"  # X - TRÁNH CHUNG: never in the same session
LEVEL_SPLIT = "!"  # ! - TÁCH BUỔI: use on different sessions
LEVEL_GOOD = "++"  # ++ SIÊU HỢP: pairs well
_LEVEL_RANK = {LEVEL_GOOD: 0, LEVEL_SPLIT: 1, LEVEL_AVOID: 2}
LEVEL_SEVERITY = {LEVEL_AVOID: "danger", LEVEL_SPLIT: "warning"}
LEVEL_PENALTY = {LEVEL_AVOID: 30, LEVEL_SPLIT: 12}
_LEVEL_EN = {
    LEVEL_AVOID: "These two should never be used in the same session: together they irritate the skin "
    "or cancel each other out. Use them at different times.",
    LEVEL_SPLIT: "These two are best used in different sessions (morning and evening, or on different nights).",
}

# Codes the app already used for well-known pairs, kept so the UI, schedules and saved data still read them.
_LEGACY: dict[frozenset[A], tuple[str, int]] = {
    frozenset({A.retinoid, A.aha}): ("retinoid_aha", 35),
    frozenset({A.retinoid, A.bha}): ("retinoid_bha", 30),
    frozenset({A.retinoid, A.benzoyl_peroxide}): ("retinoid_bpo", 35),
    frozenset({A.retinoid, A.vitamin_c}): ("retinoid_vitc", 15),
    frozenset({A.retinoid, A.pha}): ("retinoid_pha", 10),
    frozenset({A.aha, A.bha}): ("double_exfoliant", 15),
    frozenset({A.vitamin_c, A.aha}): ("vitc_acid", 10),
    frozenset({A.vitamin_c, A.bha}): ("vitc_acid", 10),
    frozenset({A.benzoyl_peroxide, A.vitamin_c}): ("bpo_vitc", 15),
    frozenset({A.benzoyl_peroxide, A.aha}): ("bpo_acid", 15),
    frozenset({A.benzoyl_peroxide, A.bha}): ("bpo_acid", 15),
    frozenset({A.sulfur, A.retinoid}): ("sulfur_drying", 10),
    frozenset({A.sulfur, A.benzoyl_peroxide}): ("sulfur_drying", 10),
    frozenset({A.sulfur, A.aha}): ("sulfur_drying", 10),
    frozenset({A.sulfur, A.bha}): ("sulfur_drying", 10),
}
LEGACY_CODES = frozenset(code for code, _ in _LEGACY.values())


def _level(raw: str) -> str:
    raw = raw.strip()
    for level in (LEVEL_GOOD, LEVEL_AVOID, LEVEL_SPLIT):
        if raw.startswith(level):
            return level
    raise ValueError(f"Unknown interaction level: {raw!r}")


def _message_vi(row: dict[str, str]) -> str:
    mechanism = row["Cơ Chế Khoa Học"].strip()
    usage = row["Cách Dùng Chuẩn (Sáng / Tối / Skin Cycling)"].strip()
    return f"{mechanism} Cách dùng: {usage}" if usage else mechanism


def class_levels() -> dict[frozenset[A], tuple[str, dict[str, str]]]:
    """Most severe matrix level (and the row that says so) for every pair of active classes."""
    best: dict[frozenset[A], tuple[str, dict[str, str]]] = {}
    for row in table.interaction_rows():
        a = table.TABLE_ID_TO_CLASS[table.table_id(row["Hoạt Chất A"])]
        b = table.TABLE_ID_TO_CLASS[table.table_id(row["Hoạt Chất B"])]
        level = _level(row["Mức Độ"])
        key = frozenset({a, b})
        if key not in best or _LEVEL_RANK[level] > _LEVEL_RANK[best[key][0]]:
            best[key] = (level, row)
    return best


def _build_rules() -> tuple[list[ConflictRule], dict[A, ConflictRule]]:
    pair_rules: list[ConflictRule] = []
    same_class: dict[A, ConflictRule] = {}
    for key, (level, row) in sorted(class_levels().items(), key=lambda kv: sorted(c.value for c in kv[0])):
        if level == LEVEL_GOOD:
            continue
        severity, penalty = LEVEL_SEVERITY[level], LEVEL_PENALTY[level]
        classes = sorted(key, key=lambda c: c.value)
        if len(classes) == 1:
            same_class[classes[0]] = ConflictRule(
                key, key, severity, penalty, "duplicate_active", _message_vi(row), _LEVEL_EN[level]
            )
            continue
        code, legacy_penalty = _LEGACY.get(key, (f"conflict_{classes[0].value}_{classes[1].value}", penalty))
        if key in _LEGACY:
            # Keep the tuned penalty, but a matrix "X" is never cheaper than the default for X.
            penalty = legacy_penalty if severity == "warning" else max(penalty, legacy_penalty)
        pair_rules.append(ConflictRule(
            frozenset({classes[0]}), frozenset({classes[1]}), severity, penalty, code,
            _message_vi(row), _LEVEL_EN[level],
        ))
    return pair_rules, same_class


# Checked between two different leave-on products used in the same session.
CONFLICT_RULES, SAME_CLASS_RULES = _build_rules()

# The matrix's peptide rows (#26 with AHA, BHA and vitamin C) are about copper peptides, which low
# pH and L-ascorbic acid break apart ("nhất là Copper Peptide"). Signal peptides such as
# palmitoyl tripeptide-1 or acetyl hexapeptide-8 sit in hundreds of creams at tiny amounts and are
# not affected, so a peptide only takes part in conflicts when the product has a copper peptide.
COPPER_PEPTIDE = re.compile(r"copper (?:tri)?peptide|ghk-cu|cu-ghk")


def conflict_classes(analysis) -> set[A]:
    """The active classes of a product as the conflict rules see them."""
    classes = set(analysis.active_classes)
    if A.peptide in classes and not any(COPPER_PEPTIDE.search(i.lower()) for i in analysis.product.ingredients):
        classes.discard(A.peptide)
    return classes

DUPLICATE_ACTIVE_PENALTY = 15

# Layering order: lower rank goes on first.
CATEGORY_RANK: dict[Category, int] = {
    Category.makeup_remover: 0,
    Category.cleanser: 1,
    Category.toner: 2,
    Category.essence: 3,
    Category.serum: 4,
    Category.treatment: 4,
    Category.eye_cream: 5,
    Category.moisturizer: 6,
    Category.sunscreen: 7,
}
ORDER_PENALTY = 10

# Categories where two products in one session is redundant.
SINGLE_PER_SESSION = {
    Category.makeup_remover,
    Category.cleanser,
    Category.moisturizer,
    Category.sunscreen,
    Category.eye_cream,
}
DUPLICATE_CATEGORY_PENALTY = 15

MAX_STEPS_PER_SESSION = 7


@dataclass(frozen=True)
class SessionRule:
    """A product type that only makes sense in one session."""

    belongs: str  # "am" | "pm": the only session it should be used in
    code: str
    severity: str
    penalty: int  # on the structure criterion
    product_penalty: int  # on the product's own "fits the routine" score
    message_vi: str
    message_en: str

    @property
    def message(self) -> str:
        return T(self.message_vi, self.message_en)


# Product types used in the wrong session. Sunscreen at night does nothing (there is no UV to
# block) and usually means it is missing from the morning, where it matters most; a makeup
# remover in the morning removes makeup nobody slept in.
SESSION_RULES: dict[Category, SessionRule] = {
    Category.sunscreen: SessionRule(
        "am", "sunscreen_pm", "warning", 15, 25,
        "{name} là kem chống nắng: buổi tối không có tia UV nên dùng không có tác dụng, còn khiến da bí và khó làm sạch. "
        "Kem chống nắng chỉ dùng buổi sáng, là bước cuối cùng.",
        "{name} is a sunscreen: there is no UV at night, so it does nothing there and only clogs the skin "
        "and makes cleansing harder. Use sunscreen in the morning, as the last step.",
    ),
    Category.makeup_remover: SessionRule(
        "pm", "makeup_remover_am", "info", 5, 10,
        "{name} là tẩy trang: buổi sáng chưa có lớp trang điểm hay kem chống nắng nào để tẩy, chỉ cần rửa mặt nhẹ. "
        "Dùng tẩy trang vào buổi tối.",
        "{name} is a makeup remover: in the morning there is no makeup or sunscreen to remove, a gentle cleanse is enough. "
        "Use it in the evening.",
    ),
}
