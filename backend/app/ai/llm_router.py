"""Hybrid Fast-Path + Mini LLM Router (OpenRouter JSON Router, default: openai/gpt-6-luna).

Architecture:
- Fast-Path (0ms, zero tokens): handles clear single-turn queries, greetings, skin quiz,
  and unambiguous Layer-1 medical hard stops.
- Mini LLM Router (~60 output tokens, temperature=0): activates ONLY on hard cases where
  regex rules hit their natural ceiling:
    1. Multi-turn conversations (natural follow-up filters, ordinal references, topic switches)
    2. Long multi-clause stories (>= 16 words)
    3. Ambiguous routine_advisory / product_handoff / active_qa / out-of-scope edge cases
    4. Ambiguous medical_stop hits containing hypothetical, past-resolved, or third-person cues
- Fail-safe: when OPENROUTER_API_KEY is unset, AI_ROUTER_MODEL is 'off'/empty, or the upstream
  call fails/times out, falls back cleanly to the deterministic Fast-Path (and keeps medical_stop
  enabled on safety verification errors).
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..config import settings
from ..scoring.kb import fold_vietnamese

log = logging.getLogger(__name__)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

ALLOWED_ROUTER_INTENTS = frozenset(
    {
        "knowledge_qa",
        "active_qa",
        "compare_qa",
        "interaction_qa",
        "product_handoff",
        "routine_advisory",
        "out_of_scope",
    }
)

_ROUTER_RETRY_AFTER_S = 180.0
_router_failed_at: float | None = None

_AMBIGUOUS_STOP_RE = re.compile(
    r"\b(?:co bi bong|bi bong da k|da ket thuc|ket thuc lieu trinh|da ngung|ngung uong|"
    r"dong nghiep|hang xom|ban than|chi gai|em gai|me minh|vo minh|con ban than|con minh|"
    r"neither|not pregnant|no longer|stopped taking|finished|khong phai|khong bi|khong co thai|khong mang thai)\b"
)
_OOS_CANDIDATE_RE = re.compile(
    r"\b(?:moc toc|hoi dau|hoi dinh dau|xit duong.*toc|duong toc|toc|dau goi|dau xa|"
    r"tham my|filler|botox|cang chi|tiem meso|nang mui|cat mi|gia bao nhieu|ton bao nhieu)\b"
)
_EXPLICIT_BUY_OR_BRAND_RE = re.compile(
    r"\b(?:goi y|tim giup|muon mua|recommend|suggest|find a|show me|looking for|duoi \d|under \d|"
    r"cerave|laroche|la roche|paula|bioderma|anessa|cosrx|eucerin|svr|vichy|avene|cetaphil|simple|cocoon|obagi|ordinary)\b"
)


def reset_llm_router_cooldown() -> None:
    global _router_failed_at
    _router_failed_at = None


def _router_enabled() -> bool:
    model = (settings.ai_router_model or "").strip()
    if not settings.openrouter_api_key or not model or model.lower() == "off":
        return False
    if _router_failed_at is not None and (time.monotonic() - _router_failed_at) < _ROUTER_RETRY_AFTER_S:
        return False
    return True


def is_ambiguous_medical_stop(text: str) -> bool:
    """True when a regex medical_stop hit contains hypothetical, past-resolved, or third-person cues."""
    folded = fold_vietnamese(text)
    return _AMBIGUOUS_STOP_RE.search(folded) is not None


def should_invoke_llm_router(
    *,
    message: str,
    history: list[Any],
    rule_intent: str,
    routine_on: bool,
    mentioned_actives: list[int],
) -> bool:
    """Decide whether to escalate from 0ms Fast-Path regex routing to the Mini LLM Router."""
    if not _router_enabled():
        return False
    if rule_intent in ("skin_quiz", "chitchat"):
        return False
    if history:
        return True
    folded = fold_vietnamese(message)
    word_count = len(folded.split())
    if rule_intent == "routine_advisory" and not routine_on:
        return True
    if word_count >= 16:
        return True
    if rule_intent == "product_handoff" and not _EXPLICIT_BUY_OR_BRAND_RE.search(folded):
        return True
    if rule_intent == "active_qa" and word_count >= 10:
        return True
    if rule_intent == "knowledge_qa" and _OOS_CANDIDATE_RE.search(folded):
        return True
    if rule_intent == "knowledge_qa" and len(mentioned_actives) >= 2:
        return True
    return False


@dataclass(frozen=True)
class LlmRouteDecision:
    intent: str
    product_query: str | None = None
    pin_index: int | None = None
    search_query: str | None = None


def _call_router_json(
    system_prompt: str,
    user_prompt: str,
    *,
    client: httpx.Client | None = None,
    timeout: float = 6.0,
    max_tokens: int = 160,
) -> dict[str, Any] | None:
    global _router_failed_at
    if not _router_enabled():
        return None
    model = settings.ai_router_model.strip()
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": settings.frontend_url,
        "X-Title": "SkinRoutine Mini LLM Router",
    }
    base_payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.0,
    }
    http = client or httpx.Client(timeout=timeout)
    try:
        # Try JSON mode first; if a model rejects response_format, retry once without it.
        payload = {**base_payload, "response_format": {"type": "json_object"}}
        resp = http.post(OPENROUTER_URL, json=payload, headers=headers, timeout=timeout)
        if resp.status_code == 400:
            resp = http.post(OPENROUTER_URL, json=base_payload, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            log.warning("Mini LLM Router (%s) returned HTTP %s", model, resp.status_code)
            if resp.status_code in (401, 402, 404, 429) or resp.status_code >= 500:
                _router_failed_at = time.monotonic()
            return None
        content = (resp.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
        m = re.search(r"\{.*\}", content.strip(), re.DOTALL)
        if not m:
            return None
        parsed = json.loads(m.group(0))
        return parsed if isinstance(parsed, dict) else None
    except Exception as exc:
        log.warning("Mini LLM Router (%s) unavailable, falling back to Fast-Path: %s", model, exc)
        _router_failed_at = time.monotonic()
        return None
    finally:
        if client is None:
            http.close()


def verify_medical_stop_with_llm(
    text: str,
    stop_code: str,
    *,
    client: httpx.Client | None = None,
) -> bool:
    """Confirm whether an ambiguous regex medical_stop hit is truly a medical hard-stop.

    Fail-safe: returns True (keep stop) on any error, timeout, or uncertainty.
    Returns False ONLY when the user is clearly NOT in the medical-stop condition (e.g. asking
    a hypothetical question 'có bị bỏng da k', stating they already finished isotretinoin months ago,
    or mentioning someone else is pregnant while explicitly saying they themselves are not).
    """
    system_prompt = (
        "You are a strict dermatology safety verifier. A regex triggered a medical hard-stop.\n"
        "Decide whether the user (or the person the user is asking for) CURRENTLY has a medical-stop condition:\n"
        "- Currently pregnant or breastfeeding/nursing\n"
        "- Currently taking oral isotretinoin\n"
        "- Currently has severe cystic/nodular acne, active eczema/psoriasis/rosacea flare, open wound, or actual burn\n"
        "- Has a suspicious changing/bleeding mole or pigmented lesion\n\n"
        "Set medical_stop=false ONLY when clearly FALSE POSITIVE, such as:\n"
        "- Hypothetical skincare question ('dán miếng dán mụn đè lên retinol có bị bỏng da không?')\n"
        "- Past resolved treatment ('đã kết thúc liệu trình uống isotretinoin hơn 18 tháng trước')\n"
        "- Explicit self-negation ('Đồng nghiệp đang mang bầu, còn bản thân mình không có thai')\n"
        'Return ONLY compact JSON: {"medical_stop": true, "reason": "short"}'
    )
    user_prompt = f"Triggered rule: {stop_code}\nConversation text: {text[:800]}"
    parsed = _call_router_json(system_prompt, user_prompt, client=client, timeout=5.0, max_tokens=80)
    if parsed is None or "medical_stop" not in parsed:
        return True
    return bool(parsed["medical_stop"])


def route_with_llm(
    *,
    message: str,
    history: list[Any],
    rule_intent: str,
    last_product_count: int = 0,
    client: httpx.Client | None = None,
) -> LlmRouteDecision | None:
    """Classify intent and resolve multi-turn product/knowledge follow-ups via Mini LLM Router."""
    hist_lines: list[str] = []
    for t in history[-4:]:
        role = getattr(t, "role", "user")
        txt = (getattr(t, "text", "") or "").strip().replace("\n", " ")[:240]
        pids = getattr(t, "product_ids", None) or []
        extra = f" [shown {len(pids)} products]" if pids else ""
        hist_lines.append(f"{role}: {txt}{extra}")
    hist_block = "\n".join(hist_lines) if hist_lines else "(none)"

    system_prompt = (
        "You are the intent router for Cica, a Vietnamese/English FACIAL skincare assistant.\n"
        "Choose the ONE best intent from:\n"
        "- knowledge_qa: skincare science, mechanisms, symptoms, pilling, post-procedure care (laser/peel/microneedling), "
        "how-to, ingredient roles (collagen, madecassoside, iron oxides), skin cycling explanation, age/teen skincare principles.\n"
        "- interaction_qa: asking whether 2+ specific actives can be combined/layered together (e.g. Retinol + Azelaic Acid, BPO + BHA).\n"
        "- compare_qa: comparing 2+ specific skincare actives head-to-head.\n"
        "- active_qa: short definition of ONE single active ('Niacinamide là gì?'). Use knowledge_qa for broader/age/how-to questions.\n"
        "- product_handoff: user wants to search, filter, buy, or review specific skincare products from our catalog "
        "(including multi-turn filters like 'lọc bỏ sulfate', 'không có hương liệu', 'unscented picks below 350k', "
        "'vài chai serum phù hợp', or asking about item #N from the previous product list).\n"
        "- routine_advisory: ONLY when user explicitly asks to build a complete personal AM/PM routine plan.\n"
        "- out_of_scope: hair/scalp growth/loss/conditioner/shampoo, invasive cosmetic procedures/pricing (filler, botox, thread lift, meso), "
        "oral supplements/pills for weight/body, weather, cooking, coding, finance, non-skincare topics.\n\n"
        "Fields to return in compact JSON:\n"
        "- intent: one of the 7 values above\n"
        "- product_query: if intent=='product_handoff' and pin_index is null, write a clean standalone catalog search query "
        "merging history context (category + skin type + price limit + free-from flags like 'không hương liệu', 'không cồn khô', 'không sulfate'). Else null.\n"
        "- pin_index: if intent=='product_handoff' and user refers to a specific item from the previous product list "
        "(0-based: 1st->0, 2nd->1, 3rd->2, last->-1), return that integer. Else null.\n"
        "- search_query: if intent=='knowledge_qa' on a multi-turn follow-up, write a concise standalone search query "
        "combining the history topic + current question (e.g. 'sau bắn laser 3 ngày đầu có được dùng tẩy da chết hay retinol không'). Else null.\n"
        'Return ONLY valid JSON: {"intent": "...", "product_query": null, "pin_index": null, "search_query": null}'
    )
    user_prompt = (
        f"Recent history:\n{hist_block}\n"
        f"Last assistant product list count: {last_product_count}\n"
        f"Rule-based tentative intent: {rule_intent}\n"
        f"Current user message: {message}"
    )
    parsed = _call_router_json(system_prompt, user_prompt, client=client, timeout=6.0, max_tokens=160)
    if not parsed:
        return None
    intent = str(parsed.get("intent") or "").strip()
    if intent not in ALLOWED_ROUTER_INTENTS:
        return None
    pq = parsed.get("product_query")
    pq_str = str(pq).strip() if isinstance(pq, str) and pq.strip() else None
    sq = parsed.get("search_query")
    sq_str = str(sq).strip() if isinstance(sq, str) and sq.strip() else None
    pin_raw = parsed.get("pin_index")
    pin_idx: int | None = None
    if isinstance(pin_raw, int) and not isinstance(pin_raw, bool) and last_product_count > 0:
        if pin_raw == -1:
            pin_idx = last_product_count - 1
        elif 0 <= pin_raw < last_product_count:
            pin_idx = pin_raw
    return LlmRouteDecision(
        intent=intent,
        product_query=pq_str,
        pin_index=pin_idx,
        search_query=sq_str,
    )
