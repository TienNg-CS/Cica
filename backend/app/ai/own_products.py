"""The signed-in person's own products (added by hand or from a label photo) in the AI chat.

Their names are made up by the person ("Kem Mây Hồng"), so the chat can't find their actives from
the words alone: a product named in a message stands for the actives the analysis found in it, the
same analysis the builder scores with.
"""

from __future__ import annotations

import re

from .. import labels as L
from ..i18n import T
from ..models import ActiveClass, Product
from ..scoring import analyze
from ..scoring.kb import fold_vietnamese
from ..scoring.table import TABLE_ID_TO_CLASS

# A name shorter than this ("Gel", "Kem") would match ordinary words in a message.
MIN_NAME_LENGTH = 5

_LIST_RE = re.compile(
    r"\b(?:(?:san pham|sp|do|my pham)\s+(?:(?:minh|to|toi|em)\s+)?(?:da\s+)?(?:tu them|tu up|tu tai len|tu nhap|da them|da luu)"
    r"|(?:san pham|sp|do)\s+(?:cua|rieng cua)\s+(?:minh|to|toi|em)"
    r"|my (?:own |saved |added )?products|products i (?:added|saved|uploaded))\b"
)

# One table id per class (the lowest), to put a product's actives through the interaction table.
_CLASS_TO_ID: dict[ActiveClass, int] = {}
for _id, _cls in sorted(TABLE_ID_TO_CLASS.items()):
    _CLASS_TO_ID.setdefault(_cls, _id)


def asks_for_list(message: str) -> bool:
    """'Sản phẩm tự thêm của mình có gì?', 'Show my products'."""
    return bool(_LIST_RE.search(fold_vietnamese(message)))


def named_in(message: str, products: list[Product]) -> list[Product]:
    """The person's products whose name appears in the message (longest names first)."""
    folded = f" {re.sub(r'[^a-z0-9]+', ' ', fold_vietnamese(message))} "
    found: list[Product] = []
    for p in sorted(products, key=lambda x: -len(x.name)):
        name = re.sub(r"[^a-z0-9]+", " ", fold_vietnamese(p.name)).strip()
        if len(name) >= MIN_NAME_LENGTH and f" {name} " in folded and p not in found:
            found.append(p)
    return found


def table_ids(products: list[Product]) -> list[int]:
    """The interaction-table ids of the actives found in these products."""
    ids: list[int] = []
    for p in products:
        for cls in sorted(analyze(p).active_classes, key=lambda c: c.value):
            i = _CLASS_TO_ID.get(cls)
            if i is not None and i not in ids:
                ids.append(i)
    return ids


def list_reply(products: list[Product]) -> str:
    if not products:
        return T(
            "Bạn chưa có sản phẩm tự thêm nào. Bạn có thể thêm ở **Kho sản phẩm** hoặc **Routine builder** "
            "(nhập tay hay chụp ảnh nhãn), rồi hỏi mình về chúng nhé.",
            "You haven't added any products of your own yet. Add one from **Products** or the **Routine builder** "
            "(by hand or from a label photo), then ask me about it.",
        )
    lines = []
    for p in products:
        actives = ", ".join(L.ACTIVE[c] for c in sorted(analyze(p).active_classes, key=lambda c: c.value)) or T(
            "chưa thấy hoạt chất chính", "no key actives found"
        )
        lines.append(f"- **{p.brand} — {p.name}** ({L.CATEGORY[p.category].lower()}): {actives}")
    head = T(
        f"Bạn có **{len(products)} sản phẩm tự thêm**:",
        f"You have **{len(products)} product{'s' if len(products) != 1 else ''} of your own**:",
    )
    tail = T(
        "Bạn có thể hỏi mình về từng sản phẩm, ví dụ *\"{name} dùng chung với retinol được không?\"*.",
        "Ask me about any of them, e.g. *\"Can I use {name} with retinol?\"*.",
    ).format(name=products[0].name)
    return "\n".join([head, *lines, "", tail])
