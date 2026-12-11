"""Routine rules: active conflicts, layering order, timing.

Rules are data. To add one, append to CONFLICT_RULES and add a test.
"""

from dataclasses import dataclass

from ..i18n import T
from ..models import ActiveClass as A
from ..models import Category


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


def _r(left, right, severity, penalty, code, vi, en) -> ConflictRule:
    return ConflictRule(frozenset(left), frozenset(right), severity, penalty, code, vi, en)


# Checked between two different leave-on products used in the same session.
CONFLICT_RULES: list[ConflictRule] = [
    _r(
        {A.retinoid}, {A.aha}, "danger", 35, "retinoid_aha",
        "Retinoid và AHA trong cùng một buổi dễ gây bong tróc, kích ứng. Nên dùng xen kẽ các tối.",
        "Retinoid and AHA in the same session often cause peeling and irritation. Alternate them on different nights.",
    ),
    _r(
        {A.retinoid}, {A.bha}, "danger", 30, "retinoid_bha",
        "Retinoid và BHA trong cùng một buổi dễ gây khô rát. Nên dùng xen kẽ các tối.",
        "Retinoid and BHA in the same session often cause dryness and stinging. Alternate them on different nights.",
    ),
    _r(
        {A.retinoid}, {A.benzoyl_peroxide}, "danger", 35, "retinoid_bpo",
        "Benzoyl peroxide có thể làm giảm hiệu quả retinoid và tăng khô rát. "
        "Nên tách ra: benzoyl peroxide buổi sáng, retinoid buổi tối.",
        "Benzoyl peroxide can make retinoids less effective and adds dryness. Split them: benzoyl peroxide in the morning, retinoid at night.",
    ),
    _r(
        {A.retinoid}, {A.vitamin_c}, "warning", 15, "retinoid_vitc",
        "Vitamin C (L-AA) và retinoid cùng buổi dễ gây châm chích. "
        "Nên dùng vitamin C buổi sáng, retinoid buổi tối.",
        "Vitamin C (L-AA) and a retinoid in the same session often sting. Use vitamin C in the morning and the retinoid at night.",
    ),
    _r(
        {A.retinoid}, {A.pha}, "warning", 10, "retinoid_pha",
        "PHA dịu hơn AHA/BHA nhưng dùng cùng retinoid vẫn có thể gây khô. Theo dõi phản ứng của da.",
        "PHA is gentler than AHA/BHA, but with a retinoid it can still dry the skin. Watch how your skin reacts.",
    ),
    _r(
        {A.aha}, {A.bha}, "warning", 15, "double_exfoliant",
        "Hai sản phẩm tẩy da chết (AHA và BHA) trong cùng một buổi dễ làm yếu hàng rào da. Nên dùng xen kẽ.",
        "Two exfoliants (AHA and BHA) in the same session can weaken the skin barrier. Alternate them.",
    ),
    _r(
        {A.vitamin_c}, {A.aha, A.bha}, "warning", 10, "vitc_acid",
        "Vitamin C (L-AA) cùng acid tẩy da chết trong một buổi làm tăng nguy cơ kích ứng.",
        "Vitamin C (L-AA) with an exfoliating acid in one session raises the risk of irritation.",
    ),
    _r(
        {A.benzoyl_peroxide}, {A.vitamin_c}, "warning", 15, "bpo_vitc",
        "Benzoyl peroxide oxy hoá vitamin C, làm giảm tác dụng của vitamin C.",
        "Benzoyl peroxide oxidises vitamin C and makes it less effective.",
    ),
    _r(
        {A.benzoyl_peroxide}, {A.aha, A.bha}, "warning", 15, "bpo_acid",
        "Benzoyl peroxide cùng acid tẩy da chết dễ gây khô, bong tróc.",
        "Benzoyl peroxide with an exfoliating acid easily causes dryness and peeling.",
    ),
    _r(
        {A.sulfur}, {A.retinoid, A.benzoyl_peroxide, A.aha, A.bha}, "warning", 10, "sulfur_drying",
        "Lưu huỳnh cùng retinoid, benzoyl peroxide hoặc acid trong một buổi dễ làm da khô, bong tróc. "
        "Nên dùng lưu huỳnh để chấm mụn vào buổi khác.",
        "Sulfur with a retinoid, benzoyl peroxide or an acid in one session easily dries and peels the skin. "
        "Use the sulfur spot treatment at another time.",
    ),
]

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
