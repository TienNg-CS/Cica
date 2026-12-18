"""Follow-up questions inside one conversation.

The chat sends the last turns (questions and the assistant's answers) with every message. This
module reads them so a short follow-up is answered in the context it was asked in:

- "Gợi ý kem chống nắng cho da dầu" -> "Cái nào dưới 200k?"     keeps sunscreen + oily skin
- "... 5 sản phẩm ..."               -> "Cái thứ 2 có hợp da nhạy cảm không?" reviews product #2
- "... 5 sản phẩm ..."               -> "Rẻ hơn nữa được không?" searches below the cheapest one shown
- "Da mình dầu, hay bị mụn ẩn"       -> "Nên dùng sữa rửa mặt nào?" searches cleansers for oily skin
- "Retinol là gì?"                   -> "Dùng buổi sáng được không?" answers about retinol
- "Tại sao kem chống nắng bị vón cục?" -> "Khắc phục thế nào?"   searches the pilling fix

Nothing is stored between conversations: everything comes from the history of the request.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..scoring.kb import fold_vietnamese
from .knowledge import detect_actives, detect_owned_and_negated_actives, has_cue

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.orm import Session

# Words that carry no topic of their own: question words, verbs of use, amounts, order, comparison.
_GENERIC_WORDS = frozenset(
    """
    co khong duoc the nao sao thi la gi bao lau nhieu may lan cach nhu vay con nua roi chua nhe nha
    a oi cau minh to ban em anh chi toi tui dung boi thoa xai lam nen can hay hoac va voi cho cua de
    khi neu bi ma o tren duoi tu den hon nhat re dat mac xin tot diu nhe manh het khoi khac phuc xu ly
    sau truoc sang buoi ngay dem moi tuan hang nong do du it cai chai loai san pham sp thu tien cuoi
    hai ba bon nam mot ket hop chung cung luc ok oke okay gium giup so sanh review gia huong lieu
    con nao ay kia nay do day vang uh um muon thich thay biet hoi them nhanh lau cham kieu dang
    gel kem sua nuoc ok mat ngung bo dung lai tiep truong hop thay the binh thuong
    tranh nhung thanh phan chat loc bo het thoi trong may goi y em hoan toan nhan tao bay hoi hang ngay o tren so giu nguyen nhu cau
    is it can i use in the morning night what about how long much does do with for my skin ok safe
    cheaper one which second first third last this that a an to and or of should will be are too
    more less often times day week any there instead then so also still yes
    under below over around about than price budget cost costs vnd ones options choices something got have has
    """.split()
)
# Words that describe skin: they narrow a question, they are not its topic ('Da nhạy cảm dùng được không?').
_SKIN_WORDS = frozenset(
    "da dau kho hon hop thuong nhay cam mun an nhon thieu yeu oily dry combination normal sensitive acne prone".split()
)
_KNOWLEDGE_QUESTION_RE = re.compile(
    r"\b(?:la gi|la sao|tai sao|vi sao|sao lai|nguyen nhan|co tac dung gi|tac dung la gi|co tac hai|co hai|"
    r"khac nhau|khac gi|phan biet|co nen|co phai|what is|what are|why|what causes|difference)\b"
)
_FOLLOWUP_OPENERS = re.compile(r"^(?:con|vay|the|the con|vay con|what about|how about|and)\b")
_FOLLOWUP_PHRASES = (
    "thi sao", "the nao", "duoc khong", "co duoc khong", "cai do", "cai nay", "chai nay", "chai do",
    "san pham nay", "san pham do", "chat nay", "no co", "dung no", "what about", "how about", "is it", "does it",
)

_ORDINAL_WORDS = {
    "nhat": 0, "dau": 0, "dau tien": 0, "1": 0, "mot": 0, "hai": 1, "2": 1, "nhi": 1, "ba": 2, "3": 2,
    "tu": 3, "bon": 3, "4": 3, "nam": 4, "5": 4,
    "first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4,
}
_ORDINAL_RE = re.compile(
    r"\b(?:cai|chai|san pham|sp|loai|mon|em|lua chon|option)\s+(?:(?:thu|so)\s+)?(nhat|nhi|hai|ba|tu|bon|nam|dau tien|[1-5])\b"
    r"|\b(?:the\s+)?(first|second|third|fourth|fifth)\s+(?:one|product|pick)\b"
)
_LAST_RE = re.compile(r"\b(?:cai|chai|san pham|sp|loai)\s+cuoi(?:\s+cung)?\b|\bthe last one\b")
_FIRST_N_RE = re.compile(r"\b(hai|2|ba|3)\s+(?:cai|chai|san pham|sp|loai)\s+dau\b|\bfirst (two|three)\b")
_CHEAPER_RE = re.compile(r"\b(?:re hon|gia mem hon|tiet kiem hon|cheaper|less expensive)\b")
_PRICIER_RE = re.compile(r"\b(?:dat hon|xin hon|cao cap hon|mac hon|more premium|pricier)\b")
_PRICE_TEXT_RE = re.compile(
    r"(?:duoi|khong qua|toi da|tam|khoang|tren|tu|under|below|over)\s*\d+(?:[.,]\d+)?\s*(?:k|trieu|tr)\b"
)
_EXCLUDE_TEXT_RE = re.compile(
    r"\b(?:khong (?:chua )?(?:huong lieu|mui thom(?: nhan tao)?|mui|chat tao mui|con(?: kho(?: bay hoi)?)?|tinh dau|(?:chat tay rua )?(?:sls|sulfate)|paraben|bit tac)|"
    r"loc bo[^.!?]{0,45}con kho(?: bay hoi)?|"
    r"fragrance[- ]?free|unscented|alcohol[- ]?free|sulfate[- ]?free|oil[- ]?free|essential oil[- ]?free|paraben[- ]?free|non[- ]?comedogenic)\b"
)
# A product line of a product answer: '- **Brand — Name** (80.000đ, ...)'. The price right after the
# bold name tells it apart from bold lines in document answers ('- **`#15 Vitamin C` & ...**: ...').
_PRODUCT_LINE_RE = re.compile(
    r"^\s*[-•*]\s*\*\*([^*`\n]{1,60}?)\s+—\s+([^*`\n]{1,160}?)\*\*\s*\((?:[^)\n]*?\d[\d.,]*\s*(?:đ|vnd|₫))",
    re.MULTILINE,
)


def _tokens(folded: str) -> list[str]:
    return re.findall(r"[a-z0-9+]+", folded)


def _category_cues() -> list[str]:
    from .products_tool import CATEGORY_CUES  # products_tool imports knowledge, not this module

    return [c for _, cues in CATEGORY_CUES for c in cues]


def category_cue_in(text: str) -> str | None:
    folded = fold_vietnamese(text)
    for cue in sorted(_category_cues(), key=len, reverse=True):
        if has_cue([cue], folded):
            return cue
    return None


def has_own_subject(message: str) -> bool:
    """Whether the message names its own topic (an active, a product type, a skin problem...)."""
    if detect_actives(message) or category_cue_in(message):
        return True
    folded = _EXCLUDE_TEXT_RE.sub(" ", fold_vietnamese(message))
    rest = [t for t in _tokens(folded) if t not in _GENERIC_WORDS and t not in _SKIN_WORDS and not t.isdigit()]
    rest = [t for t in rest if not re.fullmatch(r"\d+k?", t)]
    return bool(rest)


def is_followup(message: str, history: list[Any]) -> bool:
    """A short message that only makes sense with the turns before it."""
    if not any(getattr(t, "role", "") == "user" for t in history):
        return False
    folded = fold_vietnamese(message).strip()
    if len(folded.split()) > 18:
        return False
    if _FOLLOWUP_OPENERS.match(folded) or any(p in folded for p in _FOLLOWUP_PHRASES):
        return True
    if _ORDINAL_RE.search(folded) or _LAST_RE.search(folded) or _CHEAPER_RE.search(folded) or _PRICIER_RE.search(folded):
        return True
    return not has_own_subject(message)


@dataclass
class ConversationContext:
    """What the earlier turns of this conversation established."""

    skin_phrase: str = ""
    topic_text: str = ""
    topic_actives: list[int] = field(default_factory=list)
    product_query: str = ""
    category_cue: str | None = None
    price_phrase: str = ""
    exclude_phrases: list[str] = field(default_factory=list)
    last_product_ids: list[str] = field(default_factory=list)
    last_product_names: list[str] = field(default_factory=list)


_OWNER = r"(?:minh |cua minh |to |toi |tui |em |cau |ban )?(?:la |bi |thuoc |hoi |kha |rat |thien )?(?:da )?"
_SKIN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("da hỗn hợp thiên dầu", re.compile(r"\b(?:hon hop thien dau|hon hop dau|combination[- ]oily|combo oily)\b")),
    ("da hỗn hợp thiên khô", re.compile(r"\b(?:hon hop thien kho|hon hop kho|combination[- ]dry|combo dry)\b")),
    ("da hỗn hợp", re.compile(r"\b(?:da " + _OWNER + r"hon hop|combination skin)\b")),
    ("da dầu", re.compile(r"\b(?:da " + _OWNER + r"dau(?! den| tien)|oily skin|oily)\b")),
    ("da khô", re.compile(r"\b(?:da " + _OWNER + r"kho|dry skin)\b")),
    ("da thường", re.compile(r"\b(?:da " + _OWNER + r"thuong|normal skin)\b")),
]
_SENSITIVE_RE = re.compile(r"\b(?:nhay cam|de kich ung|sensitive)\b")


def skin_phrase_of(text: str) -> str:
    """'Da mình khô và nhạy cảm' -> 'da khô nhạy cảm'; '' when the text does not describe skin."""
    folded = fold_vietnamese(text)
    skin = next((phrase for phrase, pattern in _SKIN_PATTERNS if pattern.search(folded)), "")
    if _SENSITIVE_RE.search(folded):
        return f"{skin} nhạy cảm" if skin else "da nhạy cảm"
    return skin


def conversation_context(history: list[Any]) -> ConversationContext:
    ctx = ConversationContext()
    user_texts = [t.text for t in history if t.role == "user"]

    # Skin described anywhere earlier; the latest statement wins.
    for text in reversed(user_texts):
        phrase = skin_phrase_of(text)
        if phrase:
            ctx.skin_phrase = phrase
            break

    # The topic: the latest question that named one, with the follow-ups asked after it.
    for text in reversed(user_texts):
        if has_own_subject(text):
            ctx.topic_text = text
            _, avoided = detect_owned_and_negated_actives(text)
            ctx.topic_actives = [a for a in detect_actives(text) if a not in avoided]
            break

    # The latest product request, and what it was narrowed by.
    for text in reversed(user_texts):
        folded = fold_vietnamese(text)
        cue = category_cue_in(text)
        if ctx.category_cue is None and cue:
            ctx.category_cue = cue
            ctx.product_query = text
        if not ctx.price_phrase:
            m = _PRICE_TEXT_RE.search(folded)
            if m:
                ctx.price_phrase = m.group(0)
        for m in _EXCLUDE_TEXT_RE.finditer(folded):
            if m.group(0) not in ctx.exclude_phrases:
                ctx.exclude_phrases.append(m.group(0))
        if cue:
            break

    for turn in reversed(history):
        if turn.role != "assistant":
            continue
        ids = list(getattr(turn, "product_ids", None) or [])
        names = [f"{b.strip()} {n.strip()}" for b, n in _PRODUCT_LINE_RE.findall(turn.text)]
        if ids or names:
            ctx.last_product_ids = ids
            ctx.last_product_names = names
        break
    return ctx


def _ordinal_indexes(folded: str, count: int) -> list[int]:
    m = _FIRST_N_RE.search(folded)
    if m:
        n = 2 if (m.group(1) or m.group(2)) in ("hai", "2", "two") else 3
        return list(range(min(n, count)))
    if _LAST_RE.search(folded) and count:
        return [count - 1]
    found = [m.group(1) or m.group(2) for m in _ORDINAL_RE.finditer(folded)]
    idx = [_ORDINAL_WORDS[w] for w in found if w in _ORDINAL_WORDS]
    return [i for i in dict.fromkeys(idx) if i < count]


@dataclass
class ProductFollowup:
    query: str
    pinned_ids: list[str] = field(default_factory=list)


def _prices_of(ids: list[str], session: Session | None) -> list[int]:
    if session is None or not ids:
        return []
    from sqlalchemy import select

    from ..db import ProductRow

    rows = session.execute(select(ProductRow.id, ProductRow.price_vnd).where(ProductRow.id.in_(ids))).all()
    return [price for _, price in rows if price]


_FILLER_RE = re.compile(
    r"\b(?:co\s+)?(?:cai|chai|loai|san pham|sp|mon)\s+nao(?:\s+(?:khac|tot|hop))?\b|\b(?:co\s+)?duoc\s+khong\b"
    r"|\bco\s+khong\b|\bkhong\s*[?.!]*\s*$|\b(?:nua|thi sao|the nao|vay|con|nhi|nhe|nha|a|oi|cau|ik|di|giup|gium)\b"
    r"|\b(?:re hon|gia mem hon|tiet kiem hon|dat hon|xin hon|cao cap hon|mac hon)\b"
    r"|\b(?:which one|what about|how about|any|cheaper|pricier|is there|are there|ones|options)\b|[?!]"
)


def _product_core(message: str) -> str:
    """The words of a follow-up that narrow the search ('Có loại nào không hương liệu không?' ->
    'khong huong lieu'); question fillers would read as a comparison or a review request."""
    folded = fold_vietnamese(message)
    kept = _EXCLUDE_TEXT_RE.findall(folded)
    for phrase in kept:
        folded = folded.replace(phrase, " ")
    core = _FILLER_RE.sub(" ", folded)
    return " ".join([*kept, *core.split()])


def resolve_product_followup(
    message: str,
    history: list[Any],
    current_intent: str,
    session: Session | None = None,
) -> ProductFollowup | None:
    """The product search a follow-up asks for, built from the earlier product turn."""
    if not history or current_intent in ("medical_stop", "skin_quiz", "chitchat", "interaction_qa", "compare_qa"):
        return None
    ctx = conversation_context(history)
    folded = fold_vietnamese(message)
    shown_before = bool(ctx.last_product_ids or ctx.last_product_names)
    followup = is_followup(message, history)
    own_category = category_cue_in(message)

    # 'Cái thứ 2 có hợp da nhạy cảm không?' -> review that product.
    if shown_before:
        count = len(ctx.last_product_ids) or len(ctx.last_product_names)
        idx = _ordinal_indexes(folded, count)
        if idx:
            if ctx.last_product_ids:
                return ProductFollowup(query=f"review {message}", pinned_ids=[ctx.last_product_ids[i] for i in idx])
            names = " và ".join(ctx.last_product_names[i] for i in idx)
            return ProductFollowup(query=f"review {names} {message}")

    # A knowledge question ('Mụn nấm là gì?', 'Tại sao ...?') after a product answer starts a new topic.
    if current_intent != "product_handoff" and _KNOWLEDGE_QUESTION_RE.search(folded) and not (
        _CHEAPER_RE.search(folded) or _PRICIER_RE.search(folded) or _PRICE_TEXT_RE.search(folded)
    ):
        return None

    previous_product_turn = shown_before or ctx.category_cue is not None
    if current_intent != "product_handoff" and not (previous_product_turn and followup):
        return None
    if current_intent != "product_handoff" and not shown_before:
        return None

    parts: list[str] = []
    if not own_category and ctx.category_cue and (followup or current_intent != "product_handoff"):
        parts.append(ctx.category_cue)
    if followup and ctx.topic_actives and not detect_actives(message):
        from .products_tool import SOLVER_ID_TO_ACTIVE_CLASS
        from .active_kb import load_kb

        kb = load_kb()
        # Only actives the catalog can filter by ('kem chống nắng' also reads as the UV-filter active).
        parts.extend(
            re.sub(r"^#\d+\s+", "", kb.names[a]) for a in ctx.topic_actives[:2] if a in SOLVER_ID_TO_ACTIVE_CLASS
        )
    if ctx.skin_phrase and not skin_phrase_of(message):
        parts.append(f"cho {ctx.skin_phrase}")

    has_own_price = bool(_PRICE_TEXT_RE.search(folded))
    if _CHEAPER_RE.search(folded):
        prices = _prices_of(ctx.last_product_ids, session)
        if prices:
            parts.append(f"dưới {max(1, (min(prices) - 1) // 1000)}k")
        elif ctx.price_phrase:
            parts.append(ctx.price_phrase)
    elif _PRICIER_RE.search(folded):
        prices = _prices_of(ctx.last_product_ids, session)
        if prices:
            parts.append(f"trên {max(prices) // 1000}k")
    elif ctx.price_phrase and not has_own_price and followup and not own_category:
        parts.append(ctx.price_phrase)

    if followup and not own_category:
        parts.extend(p for p in ctx.exclude_phrases if p not in folded)

    if not parts:
        return None
    tail = _product_core(message) if followup else message
    return ProductFollowup(query=" ".join([*parts, tail]).strip())


def knowledge_followup_query(message: str, history: list[Any]) -> str | None:
    """'Khắc phục thế nào?' after 'Tại sao kem chống nắng bị vón cục?' -> both, for the document search."""
    if not is_followup(message, history):
        return None
    ctx = conversation_context(history)
    if not ctx.topic_text:
        return None
    return f"{ctx.topic_text} {message}".strip()
