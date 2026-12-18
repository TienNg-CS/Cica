"""AI Skincare Assistant orchestration service (7-Layer Hybrid RAG + OR-Tools CP-SAT + OpenRouter LLM).

Architecture guarantees:
- Layer 1 Hard Guardrail scans BOTH current message AND conversation history.
- Layer 2 Router dispatches cleanly to: medical_stop | product_handoff | interaction_qa |
  active_qa | knowledge_qa (Hybrid RAG + Citations + Refusal) | routine_advisory (CP-SAT).
- All routine outputs are generated deterministically by CP-SAT + 22-Invariant Auditor.
- All knowledge Q&A answers cite retrieved [doc_id] chunks and refuse cleanly on out-of-corpus queries.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections import deque
from collections.abc import Iterator
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import repository, user_products
from ..db import AiFeedbackRow, ProductRow, UserStateRow
from ..config import settings
from ..i18n import Lang, T, use_lang
from ..models import ActiveClass, AllergenGroup, Concern, Experience, Makeup, Product, Profile, Routine, Sensitivity, SkinType
from ..scoring import score as score_user_routine
from ..scoring.kb import fold_vietnamese
from .active_learning import get_ml_health_summary
from .knowledge import (
    COMPARE_CUES,
    INTERACTION_CUES,
    asks_about_ingestion,
    classify_intent,
    detect_actives,
    detect_medical_stop,
    detect_owned_and_negated_actives,
    extract_profile_signals,
    has_cue,
    infer_doc_types,
    is_diet_passage,
    lookup_active_info,
    lookup_interactions,
    lookup_top_active_relations,
    public_active_name,
)
from .rag_store import (
    CROSS_ENCODER_PROVIDERS,
    HybridRagStore,
    cross_encoder_rerank,
    get_rag_store,
    is_unaccented_or_teencode_vi,
    passes_rerank_confidence,
    rag_cache_stats,
    resolve_rerank_provider,
)
from .react_agent import run_react_agent
from . import followup, own_products
from .llm_router import (
    is_ambiguous_medical_stop,
    route_with_llm,
    should_invoke_llm_router,
    verify_medical_stop_with_llm,
)
from .products_tool import SOLVER_ID_TO_ACTIVE_CLASS, attach_products_to_routine_card, handle_product_query
from .product_semantic import get_product_semantic_ranker
from .solver import (
    KnowledgeBase,
    SolverProfile,
    banned_ids,
    load_kb,
    solve_routine,
    to_routine_frame,
)

log = logging.getLogger(__name__)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# ---------------------------------------------------------------------------
# API Request / Response Schemas
# ---------------------------------------------------------------------------


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str
    # Products the assistant showed in this turn, in display order ('cái thứ 2' points into it).
    product_ids: list[str] = Field(default_factory=list, max_length=10)


class InlineChoice(BaseModel):
    label: str
    value: str


class InlinePrompt(BaseModel):
    question: str
    field: str
    options: list[InlineChoice]


class AiProductCardOut(BaseModel):
    id: str
    name: str
    brand: str
    category: str
    category_label: str
    texture: str | None = None
    price_vnd: int | None = None
    size: str | None = None
    image_url: str | None = None
    shopee_url: str | None = None
    source_url: str | None = None
    active_classes: list[str] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    flag_labels: list[str] = Field(default_factory=list)
    allergen_warnings: list[str] = Field(default_factory=list)
    fit_score: int = 0
    fit_reasons: list[str] = Field(default_factory=list)
    inci_count: int = 0
    step_lt: str | None = None
    dupe_similarity: int | None = None
    dupe_of: str | None = None
    shared_ingredients: list[str] = Field(default_factory=list)
    price_savings_vnd: int | None = None


class RoutineStepOut(BaseModel):
    stage: float
    lt: str
    active_id: int | None = None
    label: str
    notes: list[str] = Field(default_factory=list)
    suggested_products: list[AiProductCardOut] = Field(default_factory=list)


class SynergyOut(BaseModel):
    pair: list[str]
    mechanism: str
    guide: str


class DroppedItemOut(BaseModel):
    active: str
    reason: str


class RoutineCardOut(BaseModel):
    eff_goal_name: str
    eff_goal_idx: int
    archetype: int
    max_ring: int
    sandwich_mode: bool
    fa_lock: bool
    skip_sunscreen_mode: bool
    rec_nights: list[str]
    solve_ms: float
    sessions: dict[str, list[RoutineStepOut]]
    synergies: list[SynergyOut] = Field(default_factory=list)
    kept_existing: list[str] = Field(default_factory=list)
    dropped_existing: list[DroppedItemOut] = Field(default_factory=list)
    estimated_total_vnd: int = 0


class FrameLinkOut(BaseModel):
    id: str
    builder_path: str


# Plain words for the interaction table's relation codes ('X TRÁNH', '! TÁCH', '++ HỢP', 'OK').
_RELATION_WORDS: dict[str, tuple[str, str]] = {
    "X": ("tránh dùng chung", "avoid using together"),
    "!": ("nên dùng tách buổi", "use at different times"),
    "++": ("rất hợp khi dùng chung", "work well together"),
}


def _relation_words(relation: str) -> str:
    for mark, (vi, en) in _RELATION_WORDS.items():
        if relation.startswith(mark):
            return T(vi, en)
    return T("dùng chung được", "fine to use together")


def _public_fact(fact: dict[str, Any]) -> dict[str, Any]:
    """An interaction row as people see it: no solver ids ('#1 Retinol') or table codes ('X - TRÁNH CHUNG')."""
    words = _relation_words(fact["relation"])
    return {
        **fact,
        "active_a": public_active_name(fact["active_a"]),
        "active_b": public_active_name(fact["active_b"]),
        "level": words[:1].upper() + words[1:],
    }


class InteractionFactOut(BaseModel):
    active_a: str
    active_b: str
    relation: str
    level: str
    mechanism: str
    guide: str


class CitationOut(BaseModel):
    doc_id: str
    title: str
    section: str
    doc_type: str
    score: float
    excerpt: str = ""
    pubmed_ids: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)


class AiChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)
    profile: Profile | None = None
    routine: Routine | None = None
    weather: Literal["hot_humid", "ac_office", "cold_dry"] = "hot_humid"
    level: int = Field(default=2, ge=1, le=3)
    existing_actives: list[int] = Field(default_factory=list)
    tolerated_existing_actives: list[int] = Field(default_factory=list)
    has_barrier_damage: bool = False
    has_fungal_acne: bool = False


class AiChatResponse(BaseModel):
    intent: str
    reply: str
    hard_stop: bool = False
    refusal: bool = False
    routine_card: RoutineCardOut | None = None
    frame: FrameLinkOut | None = None
    builder_handoff_url: str | None = None
    interactions: list[InteractionFactOut] = Field(default_factory=list)
    citations: list[CitationOut] = Field(default_factory=list)
    products: list[AiProductCardOut] = Field(default_factory=list)
    inline_prompt: InlinePrompt | None = None
    tools_used: list[str] = Field(default_factory=list)
    llm_used: bool = False


class AiSolveRequest(BaseModel):
    active_goal: int = Field(ge=0, le=14)
    skin_type: Literal["oily", "combo_oily", "combo_dry", "dry"] = "combo_oily"
    weather: Literal["hot_humid", "ac_office", "cold_dry"] = "hot_humid"
    sensitivity: Literal["low", "med", "high"] = "med"
    experience: Literal["new", "mid", "pro"] = "new"
    level: int = Field(default=2, ge=1, le=3)
    budget_vnd: int | None = Field(default=None, ge=0)
    queued_goals: list[int] = Field(default_factory=list)
    existing_actives: list[int] = Field(default_factory=list)
    tolerated_existing_actives: list[int] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    avoid_actives: list[ActiveClass] = Field(default_factory=list)
    avoid_ingredients: list[str] = Field(default_factory=list, max_length=30)
    pregnant_or_nursing: bool = False
    acne_severity: int = Field(default=0, ge=0, le=3)
    skin_disease_or_allergy: bool = False
    has_barrier_damage: bool = False
    has_fungal_acne: bool = False
    wants_skip_sunscreen: bool = False
    uses_makeup_or_waterproof_uv: bool = False
    has_eye_concern: bool = False
    has_dry_lips: bool = False
    profile: Profile | None = None
    save_frame: bool = True


class AiSolveResponse(BaseModel):
    gate_action: str
    reason: str | None = None
    routine_card: RoutineCardOut | None = None
    frame: FrameLinkOut | None = None


class AiMetaResponse(BaseModel):
    ai_llm_enabled: bool
    ai_embedding_enabled: bool
    ai_embedding_model: str = ""
    dense_index_ready: bool = False
    product_semantic_ready: bool = False
    ai_rerank_enabled: bool = False
    ai_rerank_provider: str = "off"
    rag_cache: dict[str, int] = Field(default_factory=dict)
    ai_routine_builder_enabled: bool = False
    kb_chunks_count: int
    catalog_count: int | None = None
    ml_models: dict[str, Any] = Field(default_factory=dict)
    goals: list[dict[str, Any]]
    popular_existing_actives: list[dict[str, Any]]


class AiFeedbackRequest(BaseModel):
    rating: Literal[1, -1]
    chat_id: str | None = Field(default=None, max_length=64)
    message_id: str | None = Field(default=None, max_length=64)
    user_message: str = Field(default="", max_length=2000)
    assistant_reply: str = Field(default="", max_length=6000)
    reason: Literal["inaccurate", "not_personalized", "missing_source", "other"] | None = None
    comment: str | None = Field(default=None, max_length=500)


class AiFeedbackResponse(BaseModel):
    id: int
    rating: int
    reason: str | None = None


class AiFeedbackSummaryResponse(BaseModel):
    total: int
    thumbs_up: int
    thumbs_down: int
    satisfaction_rate: float
    reasons: dict[str, int] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

CONCERN_TO_DEFAULT_GOAL: dict[Concern, int] = {
    Concern.redness: 7,
    Concern.acne: 3,
    Concern.oiliness: 6,
    Concern.dark_spots: 8,
    Concern.dullness: 9,
    Concern.dehydration: 2,
    Concern.pores: 12,
    Concern.aging: 14,
}


def _actives_named(ingredients: list[str]) -> list[int]:
    """Actives among the free-text ingredient names a person wants to avoid."""
    return [aid for name in ingredients for aid in detect_actives(name)]


def _repo_profile_to_solver_defaults(p: Profile | None) -> dict[str, Any]:
    if p is None:
        return {}
    skin_map = {
        SkinType.oily: "oily",
        SkinType.dry: "dry",
        SkinType.combination: "combo_oily",
        SkinType.normal: "combo_oily",
    }
    sens_map = {Sensitivity.low: "low", Sensitivity.medium: "med", Sensitivity.high: "high"}
    exp_map = {Experience.beginner: "new", Experience.intermediate: "mid", Experience.advanced: "pro"}
    goals = [CONCERN_TO_DEFAULT_GOAL[c] for c in p.concerns if c in CONCERN_TO_DEFAULT_GOAL]
    allergies = []
    if "essential_oil" in [a.value for a in p.allergens]:
        allergies.append("essential_oil")
    if "bha" in [a.value for a in p.avoid_actives]:
        allergies.append("salicylate")
    return {
        "avoid_active_ids": banned_ids(p.avoid_actives, _actives_named(p.avoid_ingredients)),
        "skin_type": skin_map[p.skin_type],
        "sensitivity": sens_map[p.sensitivity],
        "experience": exp_map[p.experience],
        "budget_vnd": p.budget_vnd,
        "goals": goals,
        "allergies": allergies,
        # The skin profile's weather and makeup are the same facts the solver asks about.
        "weather": p.weather.value,
        "uses_makeup": p.makeup in (Makeup.daily, Makeup.heavy),
    }


class _DailyBudget:
    """In-memory cap on paid model calls in any 24 hours (POST /ai/chat needs no sign-in)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._times: deque[float] = deque()

    def take(self, limit: int) -> bool:
        now = time.monotonic()
        with self._lock:
            while self._times and now - self._times[0] > 86_400:
                self._times.popleft()
            if len(self._times) >= limit:
                return False
            self._times.append(now)
            return True


_llm_budget = _DailyBudget()

_CITATION = re.compile(r"\[([A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+(?:#s\d+)?)\]")


def _keep_known_citations(text: str, allowed: set[str]) -> str:
    """Drop [KB-…] / [DOC-…] tags the model cited but was never given, so every citation is real."""
    allowed_bases = {a.split("#", 1)[0] for a in allowed}

    def repl(m: re.Match[str]) -> str:
        tag = m.group(1)
        return m.group(0) if tag in allowed or tag in allowed_bases else ""

    return re.sub(r"[ \t]{2,}", " ", _CITATION.sub(repl, text)).strip()


_THINK_BLOCK = re.compile(r"<(?:think|thought|reasoning)>.*?</(?:think|thought|reasoning)>", re.DOTALL | re.IGNORECASE)
_LEAKED_SCRATCHPAD = re.compile(
    r"(?:^\s*\*\s*Let'?s\b|\bThinking Process:|\bLet'?s (?:create|draft|write|respond|answer|check)\b|\bThe user (?:is asking|wants)\b)",
    re.IGNORECASE | re.MULTILINE,
)


# Reasoning models (e.g. Gemini 3.x Flash) may still spend hidden "thinking"
# tokens out of max_tokens even with effort "none", which truncates the visible
# answer mid-sentence. Callers pass the visible budget they want; we add
# headroom (only tokens actually generated are billed).
_REASONING_HEADROOM_TOKENS = 1536


def _error_snippet(resp: Any) -> str:
    """Short provider error message for logs (never includes request headers/keys)."""
    try:
        return str(getattr(resp, "text", "") or "")[:300]
    except Exception:
        return ""


_LOW_REASONING: dict[str, Any] = {"reasoning": {"effort": "low", "exclude": True}}


def _token_budget(max_tokens: int) -> int:
    return max_tokens + _REASONING_HEADROOM_TOKENS


def _sanitize_llm_output(raw: str | None) -> str | None:
    """Strip leaked reasoning blocks and reject truncated/scratchpad model outputs."""
    if not isinstance(raw, str):
        return None
    cleaned = _THINK_BLOCK.sub("", raw).strip()
    if not cleaned:
        return None
    # Strip dangling unclosed <think> tag if model ran out of tokens mid-thought
    if re.search(r"<(?:think|thought|reasoning)\b", cleaned, re.IGNORECASE):
        cleaned = re.split(r"<(?:think|thought|reasoning)\b", cleaned, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    if not cleaned or _LEAKED_SCRATCHPAD.search(cleaned):
        return None
    return cleaned


def _openrouter_chat(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 1000,
    temperature: float = 0.15,
    timeout: float = 25.0,
    client: httpx.Client | None = None,
) -> str | None:
    if not settings.openrouter_api_key:
        return None
    base_body: dict[str, Any] = {
        "model": settings.ai_chat_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": _token_budget(max_tokens),
        "temperature": temperature,
    }
    body = {**base_body, "reasoning": {"effort": "none", "exclude": True}}
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": settings.frontend_url,
        "X-Title": "SkinRoutine AI",
    }
    http = client or httpx.Client(timeout=timeout)
    try:
        resp = http.post(OPENROUTER_URL, json=body, headers=headers, timeout=timeout)
        if resp.status_code == 400:
            # Some models (e.g. Gemini 3.x) cannot disable thinking; retry with low effort.
            resp = http.post(OPENROUTER_URL, json={**base_body, **_LOW_REASONING}, headers=headers, timeout=timeout)
        if resp.status_code == 400:
            # Some providers reject the `reasoning` field entirely; retry once without it.
            resp = http.post(OPENROUTER_URL, json=base_body, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            log.warning("OpenRouter chat returned HTTP %s: %s", resp.status_code, _error_snippet(resp))
            return None
        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        content = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") == "length":
            log.warning("OpenRouter output truncated (finish_reason=length); discarding")
            return None
        cleaned = _sanitize_llm_output(content)
        if not cleaned:
            log.warning("OpenRouter output rejected after sanitization (possible reasoning leak)")
            return None
        return cleaned
    except Exception as exc:
        log.warning("OpenRouter chat call skipped: %s", exc)
        return None
    finally:
        if client is None:
            http.close()


def _openrouter_chat_stream(
    messages: list[dict[str, Any]],
    *,
    max_tokens: int = 900,
    temperature: float = 0.15,
    timeout: float = 30.0,
    client: httpx.Client | None = None,
    meta: dict[str, Any] | None = None,
) -> Iterator[str]:
    """Stream raw text deltas directly from OpenRouter (`stream: true`).

    If `meta` is given, `meta["finish_reason"]` is set from the final chunk."""
    if not settings.openrouter_api_key:
        return
    body: dict[str, Any] = {
        "model": settings.ai_chat_model,
        "messages": messages,
        "max_tokens": _token_budget(max_tokens),
        "temperature": temperature,
        "stream": True,
        "reasoning": {"effort": "none", "exclude": True},
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": settings.frontend_url,
        "X-Title": "SkinRoutine AI Stream",
    }
    http = client or httpx.Client(timeout=timeout)
    no_reasoning = {k: v for k, v in body.items() if k != "reasoning"}
    attempts = [body, {**no_reasoning, **_LOW_REASONING}, no_reasoning]
    try:
        for attempt_no, attempt_body in enumerate(attempts):
            with http.stream("POST", OPENROUTER_URL, json=attempt_body, headers=headers, timeout=timeout) as resp:
                if resp.status_code == 400 and attempt_no < len(attempts) - 1:
                    continue
                if resp.status_code != 200:
                    resp.read()
                    log.warning("OpenRouter stream returned HTTP %s: %s", resp.status_code, _error_snippet(resp))
                    return
                yield from _iter_stream_tokens(resp, meta)
                return
    except Exception as exc:
        log.warning("OpenRouter stream skipped: %s", exc)
    finally:
        if client is None:
            http.close()


def _iter_stream_tokens(resp: httpx.Response, meta: dict[str, Any] | None) -> Iterator[str]:
    in_think = False
    for raw_line in resp.iter_lines():
        line = raw_line.strip()
        if not line or not line.startswith("data:"):
            continue
        payload_str = line[5:].strip()
        if payload_str == "[DONE]":
            break
        try:
            chunk = json.loads(payload_str)
        except Exception:
            continue
        first = (chunk.get("choices") or [{}])[0]
        if meta is not None and first.get("finish_reason"):
            meta["finish_reason"] = first["finish_reason"]
        delta = first.get("delta") or {}
        token = delta.get("content")
        if not isinstance(token, str) or not token:
            continue
        if "<think>" in token.lower():
            in_think = True
            token = token.split("<think>", 1)[0]
        if in_think:
            if "</think>" in token.lower():
                in_think = False
                token = token.split("</think>", 1)[1]
            else:
                continue
        if token:
            yield token


_PROFILE_SKIN_LABELS: dict[str, tuple[str, str]] = {
    "oily": ("Da dầu", "Oily skin"),
    "combination": ("Da hỗn hợp", "Combination skin"),
    "dry": ("Da khô", "Dry skin"),
    "normal": ("Da thường", "Normal skin"),
}
_PROFILE_SENS_LABELS: dict[str, tuple[str, str]] = {
    "low": ("Ít nhạy cảm", "Low sensitivity"),
    "medium": ("Nhạy cảm vừa", "Medium sensitivity"),
    "high": ("Rất nhạy cảm", "High sensitivity"),
}
_PROFILE_EXP_LABELS: dict[str, tuple[str, str]] = {
    "beginner": ("Người mới", "Beginner"),
    "intermediate": ("Trung cấp", "Intermediate"),
    "experienced": ("Có kinh nghiệm", "Experienced"),
}
_PROFILE_CONCERN_LABELS: dict[str, tuple[str, str]] = {
    "acne": ("Mụn", "Acne"),
    "pores": ("Lỗ chân lông to", "Enlarged pores"),
    "dark_spots": ("Thâm nám / PIH", "Dark spots / PIH"),
    "dullness": ("Da xỉn màu", "Dullness"),
    "dehydration": ("Thiếu ẩm", "Dehydration"),
    "aging": ("Lão hóa", "Aging"),
    "redness": ("Đỏ rát / kích ứng", "Redness"),
    "oiliness": ("Đổ dầu nhiều", "Excess oil"),
}


def format_profile_context(profile: Profile | None, lang: Lang = "vi") -> str:
    """Summarize the user's Skin Quiz profile for personalized Q&A grounding."""
    if profile is None:
        return ""
    idx = 0 if lang == "vi" else 1
    skin = _PROFILE_SKIN_LABELS.get(profile.skin_type.value, (profile.skin_type.value, profile.skin_type.value))[idx]
    sens = _PROFILE_SENS_LABELS.get(profile.sensitivity.value, (profile.sensitivity.value, profile.sensitivity.value))[idx]
    exp = _PROFILE_EXP_LABELS.get(profile.experience.value, (profile.experience.value, profile.experience.value))[idx]
    parts = [f"{skin} · {sens} · {exp}"]
    if profile.concerns:
        concerns_txt = ", ".join(
            _PROFILE_CONCERN_LABELS.get(c.value, (c.value, c.value))[idx] for c in profile.concerns[:4]
        )
        parts.append(f"{'Mối lo chính' if lang == 'vi' else 'Main concerns'}: {concerns_txt}")
    avoids: list[str] = []
    if profile.avoid_fragrance:
        avoids.append("Hương liệu" if lang == "vi" else "Fragrance")
    avoids.extend(a.value.replace("_", " ") for a in profile.allergens[:4])
    avoids.extend(a.value.replace("_", " ") for a in profile.avoid_actives[:4])
    avoids.extend(profile.avoid_ingredients[:4])
    if profile.budget_vnd:
        parts.append(
            f"{'Ngân sách' if lang == 'vi' else 'Budget'}: ~{profile.budget_vnd:,}đ".replace(",", ".")
            if lang == "vi"
            else f"Budget: ~{profile.budget_vnd:,} VND"
        )
    if avoids:
        parts.append(f"{'Cần tránh/dị ứng' if lang == 'vi' else 'Avoid/allergies'}: {', '.join(dict.fromkeys(avoids))}")
    return " | ".join(parts)


def _profile_offline_tailor_note(
    profile: Profile | None,
    mentioned_actives: list[int],
    lang: Lang = "vi",
) -> str:
    """Concise, strictly factual profile note appended to offline KB answers when Skin Quiz is saved."""
    if profile is None:
        return ""
    summary = format_profile_context(profile, lang)
    if not summary:
        return ""
    avoid_classes = {a.value for a in profile.avoid_actives}
    conflict_names = [
        SOLVER_ID_TO_ACTIVE_CLASS[aid].value.replace("_", " ")
        for aid in mentioned_actives
        if aid in SOLVER_ID_TO_ACTIVE_CLASS and SOLVER_ID_TO_ACTIVE_CLASS[aid].value in avoid_classes
    ]
    if conflict_names:
        joined = ", ".join(dict.fromkeys(conflict_names))
        return (
            f"\n\n*Lưu ý theo hồ sơ da của bạn ({summary}): bạn đã đánh dấu tránh **{joined}**, nên cân nhắc tránh hoặc tham khảo thay thế dịu nhẹ hơn.*"
            if lang == "vi"
            else f"\n\n*Note for your skin profile ({summary}): you marked **{joined}** to avoid, so consider skipping it or choosing a gentler alternative.*"
        )
    if profile.sensitivity == Sensitivity.high or profile.experience == Experience.beginner:
        return (
            f"\n\n*Lưu ý theo hồ sơ da của bạn ({summary}): ưu tiên nồng độ thấp, patch test trước và giãn tần suất 2–3 lần/tuần khi làm quen.*"
            if lang == "vi"
            else f"\n\n*Note for your skin profile ({summary}): start low and slow (patch test first, 2–3×/week) and buffer with moisturizer.*"
        )
    return (
        f"\n\n*Đã đối chiếu theo hồ sơ da của bạn ({summary}).*"
        if lang == "vi"
        else f"\n\n*Tailored to your saved skin profile ({summary}).*"
    )


def _polish_with_openrouter(
    user_message: str,
    grounded_facts: str,
    lang: Lang,
    client: httpx.Client | None = None,
    allowed_citations: set[str] | None = None,
    history: list[ChatTurn] | None = None,
    resolved_query: str | None = None,
    profile_context: str | None = None,
) -> str | None:
    sys_prompt = (
        "Bạn là trợ lý tư vấn skincare chuyên nghiệp, thân thiện, ngắn gọn (tối đa 210 chữ). "
        "QUY TẮC CỨNG:\n"
        "- Chỉ dùng ĐÚNG dữ kiện từ phần DỮ LIỆU ĐÃ KIỂM CHỨNG bên dưới; trích dẫn mã [KB-...] nếu có.\n"
        "- Nếu có HỒ SƠ DA NGƯỜI DÙNG (Skin Quiz), hãy cá nhân hóa cách giải thích và lưu ý theo đúng loại da, độ nhạy cảm, kinh nghiệm và chất cần tránh của họ (nhưng vẫn CHỈ bám sát kiến thức trong DỮ LIỆU ĐÃ KIỂM CHỨNG, không bịa thêm).\n"
        "- Tuyệt đối KHÔNG tự bịa thêm hoạt chất, KHÔNG gợi ý tên thương hiệu mỹ phẩm ngoài đời.\n"
        "- KHÔNG kê thuốc kê đơn (Tretinoin, Adapalene, Tazarotene, Hydroquinone, Kháng sinh).\n"
        "- Nếu dữ liệu không đủ để trả lời câu hỏi, hãy nói rõ là không đủ thông tin trong kho dữ liệu.\n"
        "- Tài liệu nguồn viết bằng tiếng Anh; hãy tổng hợp và trả lời tự nhiên bằng tiếng Việt."
        if lang == "vi"
        else "You are a concise, friendly skincare assistant (max 200 words). STRICT RULES:\n"
        "- Use ONLY the VERIFIED DOCUMENTS below and cite [doc_id] when present.\n"
        "- If a USER SKIN PROFILE (from Skin Quiz) is provided, personalize the guidance to their skin type, sensitivity, experience, and allergens while staying strictly grounded in the VERIFIED DOCUMENTS.\n"
        "- NEVER invent actives, brand names, or prescription drugs.\n"
        "- If insufficient information is present, refuse politely rather than guessing.\n"
        "- Answer in clear, natural English."
    )
    ctx_parts: list[str] = []
    if profile_context:
        ctx_parts.append(f"USER SKIN PROFILE (Skin Quiz):\n{profile_context}")
    if history:
        recent = "\n".join(f"{t.role}: {t.text[:220]}" for t in history[-4:])
        ctx_parts.append(f"Recent conversation:\n{recent}")
    q_line = f"Question:\n{user_message}"
    if resolved_query and resolved_query != user_message:
        q_line += f"\n(Resolved intent/query: {resolved_query})"
    ctx_parts.append(q_line)
    ctx_parts.append(f"VERIFIED DOCUMENTS / FACTS:\n{grounded_facts}")
    out = _openrouter_chat(
        sys_prompt,
        "\n\n".join(ctx_parts),
        client=client,
    )
    if out and allowed_citations is not None:
        out = _keep_known_citations(out, allowed_citations) or None
    return out


def _chitchat_with_openrouter(
    user_message: str,
    lang: Lang,
    *,
    catalog_count: int = 978,
    history: list[ChatTurn] | None = None,
    client: httpx.Client | None = None,
) -> str | None:
    """Direct LLM reply for greetings/thanks/casual chat without invoking RAG retrieval."""
    sys_prompt = (
        "Bạn tên là **Cica** — trợ lý AI tư vấn skincare thân thiện, tự nhiên và ấm áp.\n"
        "CÁCH TRẢ LỜI:\n"
        "- Trò chuyện ngắn gọn, tự nhiên như người bạn (1–2 câu) theo đúng ngữ cảnh câu nói của người dùng.\n"
        "- KHÔNG lặp lại khuôn mẫu rập khuôn hay liệt kê danh sách đánh số (1), (2), (3) trừ khi người dùng hỏi trực tiếp bạn làm được những gì / có chức năng gì.\n"
        f"- Chỉ khi người dùng hỏi về khả năng của bạn thì mới tóm tắt ngắn gọn việc bạn hỗ trợ kiến thức 55 hoạt chất, tra cứu/review Full INCI {catalog_count} sản phẩm và Skin Quiz 6 bước.\n"
        "- Không hứa tự lên full routine nếu chưa bật tính năng và không kê thuốc kê đơn. Trả lời bằng tiếng Việt."
        if lang == "vi"
        else "Your name is **Cica** — a warm, natural AI skincare assistant.\n"
        "STYLE RULES:\n"
        "- Keep replies short and conversational (1–2 sentences) matching the user's tone.\n"
        "- Do NOT recite a numbered menu of capabilities unless the user explicitly asks what you can do.\n"
        f"- Only when asked about capabilities, briefly mention Q&A on 55 actives, searching/auditing {catalog_count} SKUs by Full INCI, and the 6-step Skin Quiz.\n"
        "- Do not promise full routine generation or prescribe drugs. Answer in English."
    )
    prompt = user_message
    if history:
        recent = "\n".join(f"{t.role}: {t.text[:180]}" for t in history[-4:])
        prompt = f"Recent conversation:\n{recent}\n\nUser: {user_message}"
    return _openrouter_chat(sys_prompt, prompt, max_tokens=260, temperature=0.7, timeout=12.0, client=client)


_EXTRA_MULTITURN_REWRITE_CUES = (
    "con neu", "neu bi", "nang hon", "het nhanh", "nen ngung", "co nen",
    "bao lau", "may lan", "truong hop", "thay bang", "them gi", "lam sao",
    "voi da minh", "da minh thi", "nhay cam thi",
    "what about", "how about", "does it", "is it", "can i", "should i",
    "how long", "how often", "for my skin", "if it", "instead", "stop using",
)


def _rewrite_query_for_rag(
    message: str,
    base_query: str,
    history: list[ChatTurn],
    *,
    llm_ok: Any,
    profile_context: str | None = None,
    client: httpx.Client | None = None,
) -> str:
    """Multi-turn Query Rewrite: resolves short follow-ups via LLM when available, or deterministic carry-over offline."""
    if not history:
        return base_query
    words = message.split()
    if len(words) > 16:
        return base_query
    folded = fold_vietnamese(message)
    is_followup = any(cue in folded for cue in (*FOLLOWUP_CUES, *_EXTRA_MULTITURN_REWRITE_CUES)) or followup.is_followup(
        message, history
    )
    if not is_followup:
        return base_query

    prior_user = next((t.text.strip() for t in reversed(history) if t.role == "user" and t.text.strip()), "")
    can_call = llm_ok() if callable(llm_ok) else bool(llm_ok)
    if can_call:
        hist_txt = "\n".join(f"{t.role}: {t.text[:220]}" for t in history[-4:])
        prof_line = f"\nUser Skin Profile: {profile_context}" if profile_context else ""
        rewritten = _openrouter_chat(
            "Rewrite the user's latest skincare follow-up into ONE self-contained Vietnamese/English search query "
            "(max 22 words) that resolves pronouns/references using the conversation history. "
            "Return ONLY the rewritten search query, nothing else.",
            f"History:\n{hist_txt}{prof_line}\n\nLatest question: {message}",
            max_tokens=60,
            timeout=6.0,
            client=client,
        )
        if rewritten and rewritten.strip():
            return rewritten.strip().strip('"').strip("'")

    # Deterministic offline multi-turn carry-over when LLM rewrite is unavailable
    if base_query == message and prior_user and len(words) <= 12:
        # Keep the prior topic concise so BM25/RRF anchors on the right chapter
        prior_trim = " ".join(prior_user.split()[:12])
        return f"{prior_trim} {message}".strip()
    return base_query


def _llm_rerank_hits(
    query: str, hits: list[dict[str, Any]], top_n: int = 3, client: httpx.Client | None = None
) -> list[dict[str, Any]]:
    """Optional lightweight LLM-as-a-reranker when AI_RERANK_ENABLED=true."""
    if not (settings.openrouter_api_key and settings.ai_rerank_enabled and len(hits) > top_n):
        return hits[:top_n]
    doc_list = "\n".join(f"{i}: [{h['doc_id']}] {h['title']} - {h['section']}" for i, h in enumerate(hits))
    out = _openrouter_chat(
        "Return ONLY comma-separated indices of the most relevant documents (up to 3), e.g. '0,2,1'.",
        f"Query: {query}\nCandidates:\n{doc_list}",
        max_tokens=30,
        timeout=10.0,
        client=client,
    )
    if not out:
        return hits[:top_n]
    chosen: list[dict[str, Any]] = []
    for tok in out.replace(" ", "").split(","):
        if tok.isdigit():
            idx = int(tok)
            if 0 <= idx < len(hits) and hits[idx] not in chosen:
                chosen.append(hits[idx])
    for h in hits:
        if len(chosen) >= top_n:
            break
        if h not in chosen:
            chosen.append(h)
    return chosen[:top_n]


def _polish_product_answer_with_openrouter(
    user_message: str,
    product_facts: str,
    lang: Lang,
    *,
    profile_context: str | None = None,
    history: list[ChatTurn] | None = None,
    client: httpx.Client | None = None,
) -> str | None:
    """Natural, strictly grounded wording for live 978-SKU product recommendations & Full-INCI audits."""
    sys_prompt = (
        "Bạn là chuyên gia tư vấn mỹ phẩm thông minh, thân thiện, ngắn gọn (tối đa 190 chữ). "
        "QUY TẮC CỨNG:\n"
        "- Chỉ phân tích, so sánh hoặc gợi ý ĐÚNG các sản phẩm, giá, hoạt chất và cảnh báo INCI trong phần DỮ LIỆU KHO SẢN PHẨM bên dưới.\n"
        "- Tuyệt đối KHÔNG tự bịa thêm tên sản phẩm, thương hiệu, giá bán hay thành phần không có trong dữ liệu.\n"
        "- Nếu có mục HỒ SƠ DA ĐÃ LƯU TỪ SKIN QUIZ bên dưới: TUYỆT ĐỐI KHÔNG được nói 'bạn chưa nói rõ loại da' hay hỏi lại loại da/mối lo đã có trong hồ sơ — hãy nêu rõ bạn đang lọc theo hồ sơ Skin Quiz của họ (loại da, độ nhạy cảm, mối lo, chất cần tránh) và chọn giải thích sát nhất!\n"
        "- Nếu người dùng yêu cầu chọn 1 sản phẩm hợp nhất, hãy chốt rõ 1 lựa chọn đứng đầu và nêu ngắn gọn vì sao hợp nhất với hồ sơ da của họ.\n"
        "- Nhấn mạnh rõ nếu có cảnh báo dị ứng/kích ứng (hương liệu, cồn khô, SLS, bít tắc) hoặc lưu ý tách buổi khi kết hợp.\n"
        "- Trả lời bằng tiếng Việt."
        if lang == "vi"
        else "You are a concise, friendly skincare product advisor (max 180 words). STRICT RULES:\n"
        "- Discuss ONLY the verified catalog products, prices, actives, and INCI flags listed below.\n"
        "- NEVER invent products, brands, prices, or ingredients not present in the facts.\n"
        "- If a SAVED SKIN QUIZ PROFILE is provided below, NEVER claim the user didn't specify their skin type or ask again for facts already in their profile — explicitly connect your pick(s) to their saved Skin Quiz profile.\n"
        "- If the user asks for 1 single best product, commit to the top #1 verified pick and briefly explain why it fits best.\n"
        "- Highlight allergen/irritant warnings or combining notes clearly. Answer in English."
    )
    parts: list[str] = []
    if profile_context:
        parts.append(
            f"HỒ SƠ DA ĐÃ LƯU TỪ SKIN QUIZ (luôn áp dụng):\n{profile_context}"
            if lang == "vi"
            else f"SAVED SKIN QUIZ PROFILE (always apply):\n{profile_context}"
        )
    if history:
        recent = "\n".join(f"{t.role}: {t.text[:180]}" for t in history[-4:])
        parts.append(f"Recent conversation:\n{recent}")
    parts.append(f"User request:\n{user_message}")
    parts.append(f"VERIFIED LIVE CATALOG PRODUCT FACTS:\n{product_facts}")
    return _openrouter_chat(
        sys_prompt,
        "\n\n".join(parts),
        client=client,
    )


_AMOUNT_IN_TEXT = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*(k|đ|d|vnd|vnđ|₫|nghìn|ngàn|nghin|ngan|triệu|trieu|tr)(?![\w])",
    re.IGNORECASE,
)
# Brand names that are also everyday words; the model may use them as words.
_BRAND_WORDS = {"simple", "fresh", "quality", "secret", "kate", "some", "acnes", "vt"}


def _amounts_vnd(text: str) -> set[int]:
    """Money amounts written in text ('315.000đ', '300k', '1,2 triệu') in đồng."""
    found: set[int] = set()
    for num, unit in _AMOUNT_IN_TEXT.findall(text):
        unit = unit.lower()
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", num):
            value = float(re.sub(r"[.,]", "", num))
        else:
            value = float(num.replace(",", "."))
        if unit == "k" or unit in ("nghìn", "ngàn", "nghin", "ngan"):
            value *= 1_000
        elif unit in ("triệu", "trieu", "tr"):
            value *= 1_000_000
        found.add(int(round(value)))
    return found


def _product_answer_is_grounded(answer: str, facts: str, user_message: str, catalog_brands: list[str]) -> bool:
    """The model's product wording may only name prices and brands that the catalog facts contain."""
    allowed_amounts = _amounts_vnd(facts) | _amounts_vnd(user_message)
    if not _amounts_vnd(answer) <= allowed_amounts:
        return False
    folded_answer = fold_vietnamese(answer)
    folded_known = fold_vietnamese(f"{facts} {user_message}")
    for brand in catalog_brands:
        b = fold_vietnamese(brand).strip()
        if len(b) < 3 or b in _BRAND_WORDS:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(b) + r"(?![a-z0-9])"
        if re.search(pattern, folded_answer) and not re.search(pattern, folded_known):
            return False
    return True


def _to_routine_card(
    solved: dict[str, Any],
    *,
    db_session: Session | None = None,
    profile: Profile | None = None,
    solver_skin_type: str = "combo_oily",
    solver_sensitivity: str = "med",
    budget_vnd: int | None = None,
    has_barrier_damage: bool = False,
    has_fungal_acne: bool = False,
    lang: Lang = "vi",
) -> RoutineCardOut:
    raw_sessions = {k: [dict(s) for s in v] for k, v in solved["sessions"].items()}
    est_total = 0
    if db_session is not None:
        raw_sessions, est_total = attach_products_to_routine_card(
            raw_sessions,
            db_session,
            profile=profile,
            solver_skin_type=solver_skin_type,
            solver_sensitivity=solver_sensitivity,
            budget_vnd=budget_vnd,
            has_barrier_damage=has_barrier_damage,
            has_fungal_acne=has_fungal_acne,
            lang=lang,
        )
    return RoutineCardOut(
        eff_goal_name=solved["eff_goal_name"],
        eff_goal_idx=solved["eff_goal_idx"],
        archetype=solved["archetype"],
        max_ring=solved["max_ring"],
        sandwich_mode=solved["sandwich_mode"],
        fa_lock=solved["fa_lock"],
        skip_sunscreen_mode=solved["skip_sunscreen_mode"],
        rec_nights=solved["rec_nights"],
        solve_ms=solved["solve_ms"],
        sessions={k: [RoutineStepOut(**s) for s in v] for k, v in raw_sessions.items()},
        synergies=[SynergyOut(**s) for s in solved["synergies"]],
        kept_existing=solved["kept_existing"],
        dropped_existing=[DroppedItemOut(**d) for d in solved["dropped_existing"]],
        estimated_total_vnd=est_total,
    )


# Words of an eating/drinking question that don't name the food itself.
_DIET_QUESTION_WORDS = {
    "uong", "an", "nuoc", "co", "dep", "da", "khong", "bi", "nhieu", "noi", "mun", "tot", "hai", "lam",
    "cho", "the", "nao", "gi", "ko", "giup", "trang", "sang", "moi", "ngay", "hay", "vien", "bo", "sung",
    "drink", "drinking", "eat", "eating", "good", "bad", "for", "skin", "does", "the", "make",
}


_VI_TO_EN_FOOD = {
    "ngot": "sugar",
    "duong": "sugar",
    "sua": "milk",
    "tra": "sugar",
    "whey": "whey",
    "dairy": "dairy",
}


def _food_terms(message: str) -> list[str]:
    from .rag_store import _tokenize

    raw = [t for t in _tokenize(fold_vietnamese(message)) if len(t) >= 3 and t not in _DIET_QUESTION_WORDS]
    expanded = list(raw)
    for t in raw:
        en = _VI_TO_EN_FOOD.get(t)
        if en and en not in expanded:
            expanded.append(en)
    return expanded


def _says_more_than_actives(message: str) -> bool:
    from .knowledge import ACTIVE_ALIASES
    from .rag_store import _tokenize

    folded = fold_vietnamese(message)
    for alias, _ in sorted(ACTIVE_ALIASES, key=lambda x: -len(x[0])):
        folded = re.sub(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", " ", folded)
    # "bôi"/"có" only restate that it is a skincare question ('Collagen bôi có tác dụng gì?').
    generic = {"gi", "acid", "la", "nao", "nhu", "tac", "dung", "cong", "what", "about", "does", "is", "ve", "boi", "co"}
    return any(t not in generic for t in _tokenize(folded))


FOLLOWUP_CUES = (
    "vay ", "the ", "con ", "chat nay", "cai do", "cai nay", "no ", "dung chung voi",
    "ket hop voi", "mix voi", "so voi", "bao lau", "nong do", "cach dung", "may lan",
    "co bi", "dung buoi", "sang hay toi", "what about", "how about", "can i mix",
)
# 'Mấy ngày thì được dùng retinol lại?' after 'Mình vừa đi laser về': the active is named, but when to
# start it again depends on what the earlier turn said happened.
_RESUME_RE = re.compile(
    r"\b(?:dung|boi|xai|thoa)\b(?:\s+[a-z0-9]+){0,3}\s+lai\b|\b(?:tro lai|quay lai)\b|\b(?:resume|again)\b"
)


def _prefer_hits_mentioning(hits: list[dict], active_ids: list[int]) -> list[dict]:
    """Stable reorder: hits naming one of ``active_ids`` in their title or section first, then those
    naming it in their text, then the rest."""
    wanted = set(active_ids)

    def rank(h: dict) -> int:
        if wanted.intersection(detect_actives(f"{h.get('title', '')}\n{h.get('section', '')}")):
            return 0
        if wanted.intersection(detect_actives(h.get("body", h.get("content", ""))[:2000])):
            return 1
        return 2

    return sorted(hits, key=rank)


def _resolve_followup_context(
    message: str,
    history: list[ChatTurn],
    mentioned_now: list[int],
    kb: KnowledgeBase,
) -> tuple[list[int], str]:
    """Carry over active/topic context from the last 1-2 user turns for short multi-turn Q&A follow-ups."""
    if not history:
        return mentioned_now, message

    folded = fold_vietnamese(message)
    is_followup = (len(folded.split()) <= 14 and any(cue in folded for cue in FOLLOWUP_CUES)) or (
        not mentioned_now and followup.is_followup(message, history)
    )
    wants_pair_from_prev = len(mentioned_now) == 1 and (
        has_cue(INTERACTION_CUES, folded) or has_cue(COMPARE_CUES, folded)
    )
    resumes_after_prev = bool(mentioned_now) and len(folded.split()) <= 14 and bool(_RESUME_RE.search(folded))
    if not (is_followup or wants_pair_from_prev or resumes_after_prev):
        return mentioned_now, message

    prior_user_msgs = [t.text for t in reversed(history) if t.role == "user"][:4]
    prior_actives: list[int] = []
    for ptxt in prior_user_msgs:
        # An active the person said they cannot use ('không dùng được retinol') is not paired.
        _, avoided = detect_owned_and_negated_actives(ptxt)
        for aid in detect_actives(ptxt):
            if aid not in prior_actives and aid not in avoided:
                prior_actives.append(aid)
        if prior_actives:
            break

    eff_actives = list(mentioned_now)
    if prior_actives:
        if wants_pair_from_prev:
            for pa in prior_actives:
                if pa not in eff_actives:
                    eff_actives.insert(0, pa)
                    break
        elif not eff_actives:
            eff_actives = prior_actives[:2]

    # The earlier question itself is the best search context ('Tại sao KCN bị vón cục?' + 'Khắc phục
    # thế nào?'); an active detected in it ('kem chống nắng' -> UV filters) is not.
    topic_query = followup.knowledge_followup_query(message, history) if not mentioned_now else None
    if topic_query:
        rag_query = topic_query
    elif prior_actives and not mentioned_now:
        ctx_names = " ".join(re.sub(r"^#\d+\s+", "", kb.names[a]) for a in prior_actives[:2])
        rag_query = f"{ctx_names} {message}".strip()
    elif prior_user_msgs and (not mentioned_now or resumes_after_prev):
        rag_query = f"{prior_user_msgs[0]} {message}".strip()
    else:
        rag_query = message
    return eff_actives, rag_query


def _active_answer(
    active_ids: list[int],
    kb: KnowledgeBase,
    polish: Any,
    extra_hits: list[dict[str, Any]] | None = None,
    lang: Lang = "vi",
) -> AiChatResponse:
    infos = lookup_active_info(active_ids, kb)
    lines = []
    for inf in infos:
        rels = lookup_top_active_relations(inf["id"], kb)
        rel_parts = []
        if rels["synergies"]:
            rel_parts.append(f"Hợp ghép (++ HỢP): {', '.join(rels['synergies'])}")
        if rels["avoids"]:
            rel_parts.append(f"Tránh cùng buổi (X TRÁNH): {', '.join(rels['avoids'])}")
        elif rels["splits"]:
            rel_parts.append(f"Nên tách buổi (! TÁCH): {', '.join(rels['splits'])}")
        rel_txt = ("\n  - " + "\n  - ".join(rel_parts)) if rel_parts else ""
        lines.append(
            f"[ACT-{inf['id']:02d}] {inf['name']} ({inf['group']})\n"
            f"  - Mức độ / Nồng độ: {inf['ring']}\n"
            f"  - Hợp nhất loại da: {', '.join(inf['best_skins']) if inf['best_skins'] else 'Tùy cơ địa'}\n"
            f"  - Phù hợp nhất cho: {', '.join(inf['top_goals']) if inf['top_goals'] else 'Hỗ trợ chăm sóc da'}\n"
            f"  - Chỉ buổi tối: {'Có' if inf['pm_only'] else 'Không'} • Mụn nấm: {inf['fa_safe']}\n"
            f"  - Lưu ý: {inf['note']}{rel_txt}"
        )
    kb_hits = [h for h in (extra_hits or []) if not h["base_doc_id"].startswith("ACT-")][:2]
    doc_lines = [f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in kb_hits]
    grounded_text = "\n\n".join(lines + doc_lines)
    allowed = {f"ACT-{inf['id']:02d}" for inf in infos} | {h["doc_id"] for h in kb_hits}
    polished = polish(grounded_text, allowed)
    offline_reply = "\n\n".join(lines)
    if lang != "vi":
        offline_reply = (
            "*An English summary is not available right now, so here is the verified active profile (in Vietnamese).*\n\n"
            + offline_reply
        )
    citations = [
        CitationOut(
            doc_id=f"ACT-{inf['id']:02d}",
            title=inf["name"],
            section="Hồ sơ hoạt chất",
            doc_type="actives_and_layering",
            score=1.0,
            excerpt=_trim_excerpt(
                f"{inf['name']} ({inf['group']}) • {inf['ring']}. {inf['note']}"
            ),
        )
        for inf in infos
    ] + [_build_citation(h, score=h["rrf_score"]) for h in kb_hits]
    return AiChatResponse(
        intent="active_qa",
        reply=polished or offline_reply,
        citations=citations,
        llm_used=bool(polished),
    )


def _build_pair_citations(facts: list[dict[str, Any]]) -> list[CitationOut]:
    """Attach verified [PAIR-55x55] matrix rows to res.citations so users and judges can verify them."""
    out: list[CitationOut] = []
    for f in facts[:3]:
        excerpt = _trim_excerpt(
            f"{f['active_a']} + {f['active_b']} → [{f['level']}]. "
            f"{T('Cơ chế', 'Mechanism')}: {f['mechanism']} "
            f"{T('Cách dùng', 'Guide')}: {f['guide']}"
        )
        out.append(
            CitationOut(
                doc_id="PAIR-55x55",
                title=T("Ma trận tương khắc & tương sinh 55 hoạt chất", "55×55 Active Interaction Matrix"),
                section=f"{f['active_a']} × {f['active_b']}",
                doc_type="actives_and_layering",
                score=1.0,
                excerpt=excerpt,
            )
        )
    return out


def _compare_answer(
    active_ids: list[int],
    kb: KnowledgeBase,
    polish: Any,
    lang: Lang,
    extra_hits: list[dict[str, Any]],
) -> AiChatResponse:
    infos = lookup_active_info(active_ids[:3], kb)
    facts = lookup_interactions(active_ids[:3], kb)
    cmp_lines = [
        f"[ACT-{inf['id']:02d}] **{inf['name']}** ({inf['group']})\n"
        f"  - Mức độ & Nồng độ: {inf['ring']}\n"
        f"  - Hợp nhất loại da: {', '.join(inf['best_skins']) if inf['best_skins'] else 'Tùy cơ địa'}\n"
        f"  - Mạnh nhất cho: {', '.join(inf['top_goals']) if inf['top_goals'] else 'Hỗ trợ chăm sóc da'}\n"
        f"  - Chỉ buổi tối: {'Có' if inf['pm_only'] else 'Không'} • Mụn nấm: {inf['fa_safe']}\n"
        f"  - Ghi chú lâm sàng: {inf['note']}"
        for inf in infos
    ]
    inter_lines = [
        f"[PAIR-55x55] Phối hợp {f['active_a']} + {f['active_b']}: [{f['level']}] — {f['guide']}"
        for f in facts[:3]
    ]
    kb_hits = [h for h in extra_hits if not h["base_doc_id"].startswith("ACT-")][:2]
    doc_lines = [f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in kb_hits]
    grounded_text = "\n\n".join(cmp_lines + inter_lines + doc_lines)
    allowed = {f"ACT-{inf['id']:02d}" for inf in infos} | {"PAIR-55x55", "MATRIX-55x55"} | {h["doc_id"] for h in kb_hits}
    polished = polish(grounded_text, allowed)
    citations = [
        CitationOut(
            doc_id=f"ACT-{inf['id']:02d}",
            title=inf["name"],
            section="So sánh hoạt chất",
            doc_type="actives_and_layering",
            score=1.0,
            excerpt=_trim_excerpt(
                f"{inf['name']} ({inf['group']}) • {inf['ring']}. {inf['note']}"
            ),
        )
        for inf in infos
    ] + _build_pair_citations([_public_fact(f) for f in facts]) + [_build_citation(h, score=h["rrf_score"]) for h in kb_hits]
    offline_cmp = "\n\n".join(cmp_lines + inter_lines)
    return AiChatResponse(
        intent="compare_qa",
        reply=polished or (
            f"So sánh nhanh các hoạt chất bạn hỏi:\n\n{offline_cmp}"
            if lang == "vi"
            else f"Side-by-side active comparison:\n\n{offline_cmp}"
        ),
        interactions=[InteractionFactOut(**f) for f in facts],
        citations=citations,
        llm_used=bool(polished),
    )


def _plain_section(content: str) -> str:
    """The chunk text for display: without its own '### title — section' line (the answer already
    names it) and with '## heading' lines shown in bold, since the chat renders only inline marks."""
    lines = content.splitlines()
    if lines and lines[0].startswith("### "):
        lines = lines[1:]
    out = [f"**{ln.lstrip('#').strip()}**" if ln.startswith("#") else ln for ln in lines]
    return "\n".join(out).strip()


_PMID_RE = re.compile(r"\bPMID\s*[:#-]?\s*(\d{6,9})\b", re.IGNORECASE)
_URL_RE = re.compile(r"https?://[^\s)\]>\"']+")


def _trim_excerpt(text: str, limit: int = 460) -> str:
    cleaned = re.sub(r"\n{3,}", "\n\n", text.strip())
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}…"


def _extract_pubmed_and_urls(h: dict[str, Any]) -> tuple[list[str], list[str]]:
    body_text = str(h.get("body") or h.get("content") or "")
    source_id = str(h.get("source_id") or "")
    source_url = str(h.get("source_url") or "")
    pmids: list[str] = []
    for src in (body_text, source_id):
        for pmid in _PMID_RE.findall(src):
            if pmid not in pmids:
                pmids.append(pmid)
            if len(pmids) >= 5:
                break
        if len(pmids) >= 5:
            break
    urls: list[str] = [f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" for pmid in pmids]
    for raw_url in (source_url, *_URL_RE.findall(body_text)):
        u = raw_url.strip().rstrip(".,;)")
        if u.startswith(("http://", "https://")) and u not in urls:
            urls.append(u)
        if len(urls) >= 6:
            break
    return pmids, urls


def _build_citation(h: dict[str, Any], *, score: float | None = None) -> CitationOut:
    pmids, urls = _extract_pubmed_and_urls(h)
    raw_body = _plain_section(str(h.get("body") or h.get("content") or ""))
    return CitationOut(
        doc_id=h["doc_id"],
        title=h["title"],
        section=h["section"],
        doc_type=h["doc_type"],
        score=score if score is not None else h.get("rerank_score", h["rrf_score"]),
        excerpt=_trim_excerpt(raw_body),
        pubmed_ids=pmids,
        source_urls=urls,
    )


_CRAG_SOFT_SKIN_CUES = (
    "da", "mat", "mun", "xai", "boi", "thoa", "kem", "serum", "rua", "noi", "hot",
    "do", "rat", "ngua", "bong", "kho", "dau", "tham", "nam", "lo chan long", "chong nang",
    "my pham", "skincare", "skin", "face", "bump", "red", "dry", "oily", "itch", "burn", "peel",
)


_OUT_OF_SCOPE_NON_SKINCARE_RE = re.compile(
    r"\b(?:dau goi|dau xa|u toc|duong toc|toc tay|toc nhuom|toc kho xo|che ngon|tri gau|rung toc|shampoo|conditioner|hair mask|dandruff|scalp|"
    r"tiem filler|filler|botox|cang chi|nang co|tiem meso|nang mui|cat mi|don cam|hut mo|phau thuat tham my)\b"
)


def _has_soft_skincare_hint(message: str) -> bool:
    folded = fold_vietnamese(message)
    if _OUT_OF_SCOPE_NON_SKINCARE_RE.search(folded):
        return False
    return any(re.search(rf"(?<![a-z0-9]){re.escape(c)}(?![a-z0-9])", folded) for c in _CRAG_SOFT_SKIN_CUES)


def _crag_reformulate_query(
    message: str,
    *,
    llm_ok: Any,
    client: httpx.Client | None = None,
) -> str | None:
    """Corrective RAG (CRAG) pass-2 reformulator: translates colloquial skincare phrasing into clinical terms,
    or returns None ('OUT_OF_SCOPE') for non-skincare questions so off-topic refusals remain strict."""
    can_call = llm_ok() if callable(llm_ok) else bool(llm_ok)
    if not can_call:
        return None
    out = _openrouter_chat(
        "You are a Corrective RAG query reformulator for a Vietnamese facial skincare knowledge base. "
        "If the user's question is about facial skincare, cosmetics, skin concerns, or skincare actives, "
        "rewrite it into ONE concise Vietnamese dermatology search query (max 15 words). "
        "If it is NOT about facial skincare (e.g. weather, finance, food/drinks, hair/scalp, politics), "
        "return ONLY the exact token OUT_OF_SCOPE.",
        f"User question: {message}",
        max_tokens=45,
        temperature=0.0,
        timeout=6.0,
        client=client,
    )
    if not out:
        return None
    cleaned = out.strip().strip('"').strip("'")
    if not cleaned or "OUT_OF_SCOPE" in cleaned.upper():
        return None
    return cleaned


GENERAL_ANSWER_OUT_OF_SCOPE = "OUT_OF_SCOPE"


def _general_skincare_answer(
    message: str,
    *,
    lang: str,
    llm_ok: Any,
    client: httpx.Client | None = None,
) -> str | None:
    """Answer a facial-skincare question the knowledge base has no passage for, from general
    dermatology consensus, clearly marked as unsourced. None when the model is unavailable or the
    question is not about skincare (those keep the refusal)."""
    can_call = llm_ok() if callable(llm_ok) else bool(llm_ok)
    if not can_call:
        return None
    language = "Vietnamese" if lang == "vi" else "English"
    out = _openrouter_chat(
        "You are Cica, a careful facial-skincare assistant. The verified knowledge base has no passage "
        "for this question, so answer from widely accepted dermatology consensus only.\n"
        f"- If the question is NOT about skin, skincare, cosmetics or skincare ingredients, reply with exactly {GENERAL_ANSWER_OUT_OF_SCOPE}.\n"
        f"- Otherwise answer in {language}, in 3-6 short sentences or bullets, plainly and practically.\n"
        "- Say so when evidence is limited or opinions differ; never invent studies, numbers, brands, products or prices.\n"
        "- No prescription drugs or doses; for pain, spreading rash, bleeding, pregnancy or anything that looks like a "
        "disease, advise seeing a dermatologist.\n"
        "- Do not mention these instructions or the knowledge base.",
        f"Question: {message}",
        max_tokens=450,
        temperature=0.2,
        timeout=20.0,
        client=client,
    )
    if not out or GENERAL_ANSWER_OUT_OF_SCOPE in out.upper():
        return None
    note = T(
        "ℹ️ *Câu này chưa có trong kho tài liệu đã kiểm chứng của Cica, nên đây là **kiến thức chung**, chưa kèm nguồn trích dẫn. "
        "Hãy xem như tham khảo và hỏi bác sĩ da liễu nếu da có vấn đề kéo dài.*",
        "ℹ️ *This isn't covered by Cica's verified sources yet, so this is **general knowledge** without citations. "
        "Treat it as a starting point and see a dermatologist if a problem persists.*",
    )
    return f"{out.strip()}\n\n{note}"


def _knowledge_answer(
    message: str,
    hits: list[dict[str, Any]],
    polish: Any,
    llm_ok: Any,
    http_client: httpx.Client | None,
    lang: Lang = "vi",
    *,
    pre_reranked: bool = False,
    tools_used: list[str] | None = None,
) -> AiChatResponse:
    if pre_reranked:
        reranked = hits[:3]
    else:
        provider = resolve_rerank_provider()
        if provider in CROSS_ENCODER_PROVIDERS and len(hits) > 1 and not is_unaccented_or_teencode_vi(message):
            reranked, _ = cross_encoder_rerank(message, hits, top_n=3, client=http_client)
        elif (
            provider == "llm"
            and len(hits) > 3
            and (llm_ok() if callable(llm_ok) else bool(llm_ok))
        ):
            reranked = _llm_rerank_hits(message, hits, top_n=3, client=http_client)
        else:
            reranked = hits[:3]
    doc_blocks = [f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in reranked]
    allowed = {h["doc_id"] for h in reranked}
    polished = polish("\n\n---\n\n".join(doc_blocks), allowed)
    citations = [_build_citation(h) for h in reranked]
    # Without a model the answer is the best-matching section itself, quoted with its source.
    top = reranked[0]
    cite_tags = " ".join(f"[{h['doc_id']}]" for h in reranked[:2])
    offline_answer = f"**{top['title']}** *({top['section']})* {cite_tags}\n\n{_plain_section(top['content'])}"
    return AiChatResponse(
        intent="knowledge_qa",
        reply=polished or offline_answer,
        citations=citations,
        tools_used=list(tools_used or []),
        llm_used=bool(polished),
    )


# ---------------------------------------------------------------------------
# Public Service Entry Points
# ---------------------------------------------------------------------------


def _catalog_count(session: Session | None) -> int:
    if session is not None:
        count = int(session.scalar(select(func.count(ProductRow.id))) or 0)
        if count:
            return count
    return len(repository.load_seed())


def record_feedback(
    request: AiFeedbackRequest,
    session: Session,
    *,
    user_id: int | None = None,
) -> AiFeedbackResponse:
    """Persist or update thumbs up/down feedback on an AI reply."""
    existing: AiFeedbackRow | None = None
    if request.message_id:
        stmt = select(AiFeedbackRow).where(AiFeedbackRow.message_id == request.message_id)
        if user_id is not None:
            stmt = stmt.where(AiFeedbackRow.user_id == user_id)
        existing = session.scalar(stmt.order_by(AiFeedbackRow.id.desc()))
    if existing is not None:
        existing.rating = request.rating
        existing.reason = request.reason
        if request.comment is not None:
            existing.comment = request.comment
        session.commit()
        session.refresh(existing)
        return AiFeedbackResponse(id=existing.id, rating=existing.rating, reason=existing.reason)

    row = AiFeedbackRow(
        user_id=user_id,
        chat_id=request.chat_id,
        message_id=request.message_id,
        user_message=request.user_message[:2000],
        assistant_reply=request.assistant_reply[:6000],
        rating=request.rating,
        reason=request.reason,
        comment=request.comment,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return AiFeedbackResponse(id=row.id, rating=row.rating, reason=row.reason)


def get_feedback_summary(session: Session) -> AiFeedbackSummaryResponse:
    rows = list(session.scalars(select(AiFeedbackRow)).all())
    total = len(rows)
    up = sum(1 for r in rows if r.rating == 1)
    down = sum(1 for r in rows if r.rating == -1)
    reasons: dict[str, int] = {}
    for r in rows:
        if r.reason:
            reasons[r.reason] = reasons.get(r.reason, 0) + 1
    rate = round(up / total, 4) if total else 0.0
    return AiFeedbackSummaryResponse(
        total=total,
        thumbs_up=up,
        thumbs_down=down,
        satisfaction_rate=rate,
        reasons=reasons,
    )


def ai_meta(
    kb: KnowledgeBase | None = None,
    rag: HybridRagStore | None = None,
    session: Session | None = None,
) -> AiMetaResponse:
    kb = kb or load_kb()
    rag = rag or get_rag_store()
    popular_ids = [1, 2, 7, 8, 9, 10, 14, 15, 16, 25, 27, 28, 34, 39, 40]
    embed_enabled = bool(settings.openrouter_api_key and settings.ai_embedding_model)
    dense_ready = bool(embed_enabled and (rag.dense_ready or rag._try_load_dense_cache() is not None))
    prod_sem = get_product_semantic_ranker()
    prod_sem_ready = bool(embed_enabled and (prod_sem.ready or prod_sem.try_load_cache()))
    rerank_provider = resolve_rerank_provider()
    return AiMetaResponse(
        ai_llm_enabled=bool(settings.openrouter_api_key),
        ai_embedding_enabled=embed_enabled,
        ai_embedding_model=settings.ai_embedding_model if embed_enabled else "",
        dense_index_ready=dense_ready,
        product_semantic_ready=prod_sem_ready,
        ai_rerank_enabled=rerank_provider != "off",
        ai_rerank_provider=rerank_provider,
        rag_cache=rag_cache_stats(),
        ai_routine_builder_enabled=bool(settings.ai_routine_builder_enabled),
        kb_chunks_count=len(rag.chunks),
        catalog_count=_catalog_count(session),
        ml_models=get_ml_health_summary(session=session),
        goals=[{"idx": i, "label": kb.prob_names[i]} for i in range(15)],
        popular_existing_actives=[{"id": aid, "label": kb.names[aid]} for aid in popular_ids],
    )


def get_ml_health(session: Session | None = None) -> dict[str, Any]:
    """Return live Phase-2/Phase-3 ML & active-learning health summary."""
    return get_ml_health_summary(session=session)


def handle_solve(request: AiSolveRequest, session: Session, kb: KnowledgeBase | None = None) -> AiSolveResponse:
    kb = kb or load_kb()
    prof = SolverProfile(
        active_goal=request.active_goal,
        skin_type=request.skin_type,
        weather=request.weather,
        sensitivity=request.sensitivity,
        experience=request.experience,
        level=request.level,
        budget_vnd=request.budget_vnd,
        queued_goals=request.queued_goals,
        existing_actives=request.existing_actives,
        tolerated_existing_actives=request.tolerated_existing_actives,
        allergies=request.allergies,
        avoid_active_ids=banned_ids(request.avoid_actives, _actives_named(request.avoid_ingredients)),
        pregnant_or_nursing=request.pregnant_or_nursing,
        acne_severity=request.acne_severity,
        skin_disease_or_allergy=request.skin_disease_or_allergy,
        has_barrier_damage=request.has_barrier_damage,
        has_fungal_acne=request.has_fungal_acne,
        wants_skip_sunscreen=request.wants_skip_sunscreen,
        uses_makeup_or_waterproof_uv=request.uses_makeup_or_waterproof_uv,
        has_eye_concern=request.has_eye_concern,
        has_dry_lips=request.has_dry_lips,
    )
    solved = solve_routine(prof, kb)
    if solved["gate_action"] != "PROCEED":
        return AiSolveResponse(gate_action=solved["gate_action"], reason=solved["reason"])

    frame_out: FrameLinkOut | None = None
    if request.save_frame:
        frame = to_routine_frame(prof, solved, kb, base_profile=request.profile)
        # Keep the avoid list on the frame, so the builder warns about products that contain them.
        frame.profile = Profile.model_validate(
            {
                **frame.profile.model_dump(),
                "allergens": [AllergenGroup.essential_oil] if "essential_oil" in request.allergies else [],
                "avoid_actives": request.avoid_actives,
                "avoid_ingredients": request.avoid_ingredients,
            }
        )
        fid = repository.create_frame(session, frame)
        frame_out = FrameLinkOut(id=fid, builder_path=f"/builder?frame={fid}")

    return AiSolveResponse(
        gate_action="PROCEED",
        routine_card=_to_routine_card(
            solved,
            db_session=session,
            profile=request.profile,
            solver_skin_type=request.skin_type,
            solver_sensitivity=request.sensitivity,
            budget_vnd=request.budget_vnd,
            has_barrier_damage=request.has_barrier_damage,
            has_fungal_acne=request.has_fungal_acne,
        ),
        frame=frame_out,
    )


_SKIN_TYPE_WORDS: dict[str, tuple[str, str]] = {
    "oily": ("da dầu", "oily skin"),
    "combo_oily": ("da hỗn hợp thiên dầu", "combination-oily skin"),
    "combo_dry": ("da hỗn hợp thiên khô", "combination-dry skin"),
    "dry": ("da khô", "dry skin"),
}


def _paused_routine_next_steps(request: AiChatRequest, combined_text: str) -> InlinePrompt:
    """While the routine builder is paused, offer the core product searches for the user's skin type."""
    skin = extract_profile_signals(combined_text).get("skin_type") or _repo_profile_to_solver_defaults(
        request.profile
    ).get("skin_type")
    vi_skin, en_skin = _SKIN_TYPE_WORDS.get(skin or "", ("", ""))
    vi_for = f" cho {vi_skin}" if vi_skin else ""
    en_for = f" for {en_skin}" if en_skin else ""
    steps = [
        ("Sữa rửa mặt", "Cleanser", "Gợi ý sữa rửa mặt", "Recommend a cleanser"),
        ("Kem dưỡng", "Moisturizer", "Gợi ý kem dưỡng", "Recommend a moisturizer"),
        ("Kem chống nắng", "Sunscreen", "Gợi ý kem chống nắng", "Recommend a sunscreen"),
    ]
    options = [
        InlineChoice(label=T(vi_label, en_label), value=T(f"{vi_ask}{vi_for}", f"{en_ask}{en_for}"))
        for vi_label, en_label, vi_ask, en_ask in steps
    ]
    options.append(
        InlineChoice(
            label=T("Thứ tự thoa các bước", "Order of steps"),
            value=T("Thứ tự thoa các bước skincare thế nào?", "What order should skincare steps go in?"),
        )
    )
    return InlinePrompt(
        question=T("Bắt đầu từ 3 bước cơ bản:", "Start from the three basic steps:"),
        field="routine_next_step",
        options=options,
    )


_PRODUCT_FOLLOWUP_ALT_CUES = (
    "re hon", "dat hon", "mac hon", "tot hon", "diu hon", "nhe hon", "chai nao", "loai nao",
    "cai nao", "khong huong lieu", "khong con", "khac khong", "con chai", "con loai",
    "nang tone", "khong nang tone", "kiem dau", "cap am", "dang gel", "dang sua", "dang kem",
    "nhay cam", "cheaper", "gentler", "alternative", "fragrance free", "alcohol free",
    "hop nhat", "phu hop nhat", "tot nhat", "1 san pham", "mot san pham", "1 chai", "mot chai",
    "chon 1", "chon giup", "nen chon", "san pham nao", "top 1", "best one", "pick one", "which one",
    "1 product", "best match",
)
_PRODUCT_FOLLOWUP_SAME_CUES = (
    "no co", "chai nay", "chai do", "san pham nay", "san pham do", "cai nay", "cai do",
    "bit tac", "gay mun", "huong lieu", "con kho", "hop da", "review no",
    "gia bao nhieu", "bao nhieu tien", "gia may", "does it",
)


_ACCEPT_OFFER_RE = re.compile(
    r"^\s*(?:(?:co+|ok+e*|oki+|duoc|vang|da|uhm?|um+|yes|sure|please)\b[,.\s!]*)?"
    r"(?:goi\s+y|chi\s+(?:minh|to|giup)|huong\s+dan|noi\s+(?:ro|them|di)|xem\s+(?:thu|nao)|thu\s+(?:xem|di)|"
    r"(?:chon\s+|tim\s+|goi\s+y\s+)?(?:1|mot)\s+(?:san\s+pham|sp|chai|cai|loai)|"
    r"co+\s*(?:a|nha|nhe|chu|chứ|di|ik)?|ok+e*|oki+|duoc\s*(?:do|nha|a)?|vang|da|yes|sure|go\s+ahead|tell\s+me)"
    r"(?:\s+(?:a|ik+|di|nha+|nhe+|voi|giup|minh|to|cau|ban|cica|thoi|nhé|nha))*\s*[!?.,~\s]*$"
)


def _resolve_offer_acceptance(
    message: str,
    history: list[ChatTurn],
    kb: KnowledgeBase,
) -> tuple[str, list[int], str] | None:
    """When the assistant's previous message offered a follow-up (e.g. 'Bạn muốn mình gợi ý cách
    đưa PDRN vào routine hiện tại không?') and the user replies 'Gợi ý ik cậu' / 'Có' / 'Ok',
    resolve to the offered intent, actives, and self-contained query."""
    if not history or history[-1].role != "assistant":
        return None
    last_asst = history[-1].text
    if "?" not in last_asst:
        return None
    folded = fold_vietnamese(message)
    if len(folded.split()) > 8 or not _ACCEPT_OFFER_RE.match(folded):
        return None

    # Focus on the question sentence(s) of the assistant's reply first.
    q_tail = last_asst.splitlines()[-1]
    asst_acts = detect_actives(q_tail) or detect_actives(last_asst)
    prior_user = next((t.text for t in reversed(history) if t.role == "user"), "")
    eff_acts = asst_acts or detect_actives(prior_user)
    act_names = " ".join(re.sub(r"^#\d+\s+", "", kb.names[a]) for a in eff_acts[:2])
    tail_f = fold_vietnamese(q_tail)

    if any(k in tail_f for k in ("san pham", "chai", "tim ", "chon ")):
        one_prefix = (
            "1 sản phẩm hợp nhất"
            if re.search(r"\b(?:1|mot)\s+(?:san pham|sp|chai|cai|loai)\b", folded)
            else "sản phẩm"
        )
        prod_q = f"Gợi ý {one_prefix} {act_names}".strip()
        return ("product_handoff", eff_acts, prod_q)

    # Routine integration / usage / layering offer -> answer from KB layering & active docs.
    topic = "cách dùng thứ tự đưa vào routine phối hợp sáng tối"
    if act_names:
        return ("knowledge_qa", eff_acts, f"{act_names} {topic}")
    if prior_user:
        return ("knowledge_qa", eff_acts, f"{prior_user} {topic}")
    return None


def _resolve_product_followup(
    message: str,
    history: list[ChatTurn],
    current_intent: str,
) -> str | None:
    """Carry over prior product search/audit context when the user asks a short product follow-up."""
    if not history or current_intent in ("medical_stop", "skin_quiz", "chitchat", "interaction_qa", "compare_qa", "product_handoff"):
        return None
    folded = fold_vietnamese(message)
    if len(folded.split()) > 14:
        return None
    is_alt = any(cue in folded for cue in _PRODUCT_FOLLOWUP_ALT_CUES)
    is_same = any(cue in folded for cue in _PRODUCT_FOLLOWUP_SAME_CUES)
    if not (is_alt or is_same):
        return None

    from .products_tool import BRAND_SHORT_ALIASES, CATEGORY_CUES

    prior_user_msgs = [t.text for t in reversed(history) if t.role == "user"][:3]
    for prev in prior_user_msgs:
        prev_intent = classify_intent(prev, detect_actives(prev), extract_profile_signals(prev))
        if prev_intent != "product_handoff":
            continue
        prev_f = fold_vietnamese(prev)
        parts: list[str] = []
        # Always preserve category & active context from the prior product query.
        for _, cues in CATEGORY_CUES:
            for c in cues:
                if has_cue([c], prev_f):
                    parts.append(c)
                    break
        for aid in detect_actives(prev):
            parts.append(re.sub(r"^#\d+\s+", "", load_kb().names[aid]))
        if is_same:
            # Asking about that specific bottle ("Nó có gây bít tắc không?") -> keep brand/product tokens.
            parts.insert(0, prev)
        else:
            # Asking for alternatives ("Còn chai nào rẻ hơn không?") -> drop brand lock if present, keep category/actives.
            if "re hon" in folded or "cheaper" in folded:
                parts.append("giá rẻ")
            if not parts:
                # Fallback: strip known brand names and carry remaining context.
                cleaned = prev_f
                for alias in BRAND_SHORT_ALIASES:
                    cleaned = re.sub(rf"\b{re.escape(alias)}\b", " ", cleaned)
                parts.append(cleaned.strip())
        merged = " ".join(p for p in [*parts, message] if p).strip()
        return merged or message
    return None


_VI_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]",
    re.IGNORECASE,
)
_ASCII_WORD_RE = re.compile(r"[a-z]+")
_VI_UNACCENTED_WORDS = frozenset(
    {
        "khong", "duoc", "la", "gi", "cua", "cho", "voi", "nhu", "nao", "sao",
        "minh", "ban", "cau", "to", "bi", "nen", "dung", "boi", "thoa", "da",
        "mun", "tham", "kem", "sua", "rua", "mat", "chong", "nang", "duong",
        "goi", "tim", "so", "sanh", "chung", "co", "hay", "nha", "nhe", "voi",
    }
)
_EN_FUNCTION_WORDS = frozenset(
    {
        "the", "is", "are", "was", "were", "can", "could", "should", "would", "will",
        "do", "does", "did", "how", "what", "why", "when", "where", "which", "who",
        "my", "your", "our", "this", "that", "these", "those", "with", "without",
        "for", "from", "about", "into", "between", "and", "or", "but", "not", "use",
        "using", "used", "mix", "combine", "layer", "apply", "recommend", "suggest",
        "compare", "difference", "help", "please", "thank", "thanks", "hello", "hey",
        "skin", "oily", "dry", "sensitive", "acne", "cleanser", "moisturizer", "sunscreen",
        "barrier", "routine", "safe", "pregnant", "good", "best", "bad",
    }
)
_EN_STRONG_STARTERS = frozenset(
    {"how", "what", "why", "can", "should", "is", "are", "do", "does", "recommend", "suggest", "compare", "hello", "thanks", "thank"}
)


def detect_message_lang(text: str, fallback: Lang = "vi") -> Lang:
    """Detect Vietnamese vs English from the chat message; fall back to UI lang for bare INCI terms."""
    stripped = (text or "").strip()
    if not stripped:
        return fallback
    if _VI_DIACRITIC_RE.search(stripped):
        return "vi"
    words = _ASCII_WORD_RE.findall(stripped.lower())
    if not words:
        return fallback
    vi_hits = sum(1 for w in words if w in _VI_UNACCENTED_WORDS)
    if vi_hits >= 2:
        return "vi"
    en_hits = sum(1 for w in words if w in _EN_FUNCTION_WORDS)
    if en_hits >= 2 or (en_hits == 1 and words[0] in _EN_STRONG_STARTERS and vi_hits == 0):
        return "en"
    return fallback


def _clean_active_label(name: str) -> str:
    return re.sub(r"^#\d+\s+", "", name).strip()


def _build_smart_followups(
    resp: AiChatResponse,
    *,
    user_message: str,
    mentioned_actives: list[int],
    kb: KnowledgeBase,
    lang: Lang,
    profile: Profile | None,
) -> InlinePrompt | None:
    """Attach 2-3 contextual follow-up chips (0 extra LLM calls) to guide the next turn."""
    if resp.hard_stop or resp.refusal or resp.inline_prompt is not None:
        return None
    if resp.intent not in ("knowledge_qa", "active_qa", "compare_qa", "interaction_qa", "product_handoff", "multi_tool_agent", "routine_doctor"):
        return None

    vi = lang == "vi"
    user_folded = fold_vietnamese(user_message)
    candidates: list[tuple[str, str]] = []

    if resp.intent == "active_qa" and mentioned_actives:
        act = _clean_active_label(kb.names[mentioned_actives[0]])
        candidates = (
            [
                (f"Tìm sản phẩm chứa {act}", f"Gợi ý sản phẩm chứa {act}"),
                (f"Cách dùng & thứ tự thoa {act}", f"Cách dùng {act} và thứ tự thoa chuẩn sáng tối?"),
                (f"{act} kỵ với chất nào?", f"{act} không nên dùng chung với hoạt chất nào?"),
            ]
            if vi
            else [
                (f"Find products with {act}", f"Recommend products containing {act}"),
                (f"How to layer {act}", f"How should I use and layer {act} in my routine?"),
                (f"Conflicts with {act}", f"What actives should not be mixed with {act}?"),
            ]
        )
    elif resp.intent == "compare_qa" and len(mentioned_actives) >= 2:
        a = _clean_active_label(kb.names[mentioned_actives[0]])
        b = _clean_active_label(kb.names[mentioned_actives[1]])
        candidates = (
            [
                (f"Dùng chung {a} + {b} được không?", f"Dùng chung {a} với {b} được không?"),
                (f"Tìm sản phẩm chứa {a}", f"Gợi ý sản phẩm chứa {a}"),
                (f"Tìm sản phẩm chứa {b}", f"Gợi ý sản phẩm chứa {b}"),
            ]
            if vi
            else [
                (f"Can I mix {a} + {b}?", f"Can I use {a} together with {b}?"),
                (f"Find {a} products", f"Recommend products containing {a}"),
                (f"Find {b} products", f"Recommend products containing {b}"),
            ]
        )
    elif resp.intent == "interaction_qa":
        candidates = (
            [
                ("Cách chia lịch Skin Cycling 4 tối", "Skin Cycling 4 tối thực hiện như thế nào?"),
                ("Thứ tự thoa các bước chuẩn", "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?"),
                ("Tìm kem dưỡng phục hồi hàng rào da", "Gợi ý kem dưỡng phục hồi hàng rào da dịu nhẹ"),
            ]
            if vi
            else [
                ("4-night Skin Cycling guide", "How does 4-night Skin Cycling work?"),
                ("Proper layering order", "What is the proper AM/PM skincare layering order?"),
                ("Find a barrier-repair cream", "Recommend a gentle barrier-repair moisturizer"),
            ]
        )
    elif resp.intent == "product_handoff" and resp.products:
        candidates = (
            [
                ("Lọc dịu nhẹ hơn, không hương liệu", "Có lựa chọn nào dịu nhẹ hơn không hương liệu không?"),
                ("Tìm chai rẻ hơn dưới 300k", "Có chai nào tương tự giá rẻ hơn dưới 300k không?"),
                ("Thứ tự thoa chuẩn trong routine", "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?"),
            ]
            if vi
            else [
                ("Gentler fragrance-free picks", "Any gentler fragrance-free alternatives?"),
                ("Cheaper options under 300k", "Any cheaper options under 300k?"),
                ("How to layer in routine", "What is the proper skincare layering order?"),
            ]
        )
    elif resp.intent == "routine_doctor":
        candidates = (
            [
                ("Cách chia lịch Skin Cycling 4 tối", "Skin Cycling 4 tối thực hiện như thế nào?"),
                ("Tìm kem dưỡng phục hồi dịu nhẹ", "Gợi ý kem dưỡng phục hồi không hương liệu cho da nhạy cảm"),
                ("Thứ tự thoa các bước chuẩn sáng tối", "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?"),
            ]
            if vi
            else [
                ("4-night Skin Cycling schedule", "How does 4-night Skin Cycling work?"),
                ("Gentle barrier-repair cream", "Recommend a fragrance-free barrier repair moisturizer"),
                ("Proper AM/PM layering order", "What is the proper AM/PM skincare layering order?"),
            ]
        )
    elif resp.intent == "multi_tool_agent":
        candidates = (
            [
                ("Cách chia lịch Skin Cycling 4 tối", "Skin Cycling 4 tối thực hiện như thế nào?"),
                ("Lọc sản phẩm dịu nhẹ không hương liệu", "Có lựa chọn nào dịu nhẹ hơn không hương liệu không?"),
                ("Thứ tự thoa các bước chuẩn sáng tối", "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?"),
            ]
            if vi
            else [
                ("4-night Skin Cycling schedule", "How does 4-night Skin Cycling work?"),
                ("Gentler fragrance-free picks", "Any gentler fragrance-free alternatives?"),
                ("Proper AM/PM layering order", "What is the proper AM/PM skincare layering order?"),
            ]
        )
    elif resp.intent == "knowledge_qa":
        top_doc = resp.citations[0].doc_id if resp.citations else ""
        if top_doc.startswith("KB-TRBL"):
            candidates = (
                [
                    ("Cách phục hồi hàng rào da yếu", "Cách phục hồi hàng rào bảo vệ da bị tổn thương?"),
                    ("Tìm kem dưỡng phục hồi dịu nhẹ", "Gợi ý kem dưỡng phục hồi không hương liệu cho da nhạy cảm"),
                    ("Cách Patch Test hoạt chất mới", "Cách làm quen hoạt chất mới và Patch Test an toàn?"),
                ]
                if vi
                else [
                    ("Barrier repair guide", "How do I repair a damaged skin barrier?"),
                    ("Gentle barrier creams", "Recommend a fragrance-free barrier repair moisturizer"),
                    ("Safe patch testing", "How should I patch test and onboard new actives?"),
                ]
            )
        elif top_doc.startswith(("KB-CLN", "KB-SUN", "KB-SCI-02")):
            candidates = (
                [
                    ("Tìm KCN dịu nhẹ hợp hồ sơ da", "Gợi ý kem chống nắng phù hợp hồ sơ da của mình"),
                    ("Cách nhũ hóa dầu tẩy trang chuẩn", "Cách nhũ hóa dầu tẩy trang chuẩn để không bị mụn ẩn?"),
                    ("Tìm sữa rửa mặt pH dịu nhẹ", "Gợi ý sữa rửa mặt dịu nhẹ không hương liệu"),
                ]
                if vi
                else [
                    ("Find sunscreen for my skin", "Recommend a sunscreen suited to my skin profile"),
                    ("How to emulsify cleansing oil", "How do I emulsify cleansing oil properly?"),
                    ("Gentle cleansers", "Recommend a gentle fragrance-free cleanser"),
                ]
            )
        elif top_doc.startswith(("KB-ACNE", "KB-DIAG")):
            candidates = (
                [
                    ("Phân biệt đẩy mụn vs kích ứng", "Phân biệt đẩy mụn Purging với kích ứng Breakout?"),
                    ("So sánh AHA và BHA", "So sánh AHA và BHA cho da dầu mụn?"),
                    ("Tìm sản phẩm trị mụn chứa BHA", "Gợi ý sản phẩm chứa BHA cho da mụn"),
                ]
                if vi
                else [
                    ("Purging vs Irritation", "How do I tell Purging apart from Irritation?"),
                    ("Compare AHA vs BHA", "Compare AHA and BHA for acne-prone skin"),
                    ("Find BHA products", "Recommend BHA products for acne"),
                ]
            )
        elif top_doc.startswith("KB-PIG"):
            candidates = (
                [
                    ("Phân biệt thâm đỏ PIE & thâm đen PIH", "Phân biệt thâm đỏ PIE và thâm đen PIH?"),
                    ("Tìm serum mờ thâm Niacinamide", "Gợi ý serum chứa Niacinamide hoặc Tranexamic Acid mờ thâm"),
                    ("Chọn KCN bảo vệ thâm nám", "SPF 30 và SPF 50 khác nhau thế nào, có cần bôi lại KCN trong nhà không?"),
                ]
                if vi
                else [
                    ("PIE vs PIH marks", "What is the difference between PIE and PIH marks?"),
                    ("Dark-spot serums", "Recommend dark-spot serums with Niacinamide or Tranexamic Acid"),
                    ("Sunscreen for dark spots", "How much sunscreen do I need and should I reapply indoors?"),
                ]
            )
        else:
            candidates = (
                [
                    ("Thứ tự thoa chuẩn sáng tối", "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?"),
                    ("Cách Patch Test hoạt chất mới", "Cách làm quen hoạt chất mới và Patch Test an toàn?"),
                ]
                if vi
                else [
                    ("AM/PM layering order", "What is the proper AM/PM skincare layering order?"),
                    ("How to patch test", "How should I safely patch test new actives?"),
                ]
            )
            if profile is None:
                candidates.append(
                    ("Làm Skin Quiz cá nhân hóa", "__OPEN_SKIN_QUIZ__")
                    if vi
                    else ("Take Skin Quiz to personalize", "__OPEN_SKIN_QUIZ__")
                )
            else:
                candidates.append(
                    ("Tìm sản phẩm hợp hồ sơ da", "Gợi ý sữa rửa mặt dịu nhẹ phù hợp hồ sơ da của mình")
                    if vi
                    else ("Find products for my skin", "Recommend a gentle cleanser for my skin profile")
                )

    options: list[InlineChoice] = []
    for lbl, val in candidates:
        val_f = fold_vietnamese(val)
        # Skip chips that repeat the user's exact question
        if val != "__OPEN_SKIN_QUIZ__" and (val_f == user_folded or (len(user_folded) >= 12 and user_folded in val_f)):
            continue
        options.append(InlineChoice(label=lbl, value=val))
        if len(options) >= 3:
            break
    if not options:
        return None
    return InlinePrompt(
        question=T("Gợi ý hỏi tiếp:", "Suggested follow-ups:"),
        field="smart_followup",
        options=options,
    )


_ROUTINE_DOCTOR_CUES = (
    "kham routine", "cham diem routine", "danh gia routine", "kiem tra routine",
    "review routine", "sua routine", "routine hien tai", "routine cua minh",
    "routine cua to", "xem routine", "routine doctor", "audit my routine",
    "check my routine", "grade my routine", "review my routine", "diagnose my routine",
    "fix my routine",
)


_ROUTINE_DOCTOR_RE = re.compile(
    r"\b(?:audit|check|review|grade|diagnose|fix)\s+(?:my\s+)?(?:current\s+)?routine\b"
)


def _is_routine_doctor_query(message: str) -> bool:
    folded = fold_vietnamese(message)
    return any(cue in folded for cue in _ROUTINE_DOCTOR_CUES) or bool(_ROUTINE_DOCTOR_RE.search(folded))


def _load_effective_routine_and_profile(
    request: AiChatRequest,
    session: Session | None,
    user_id: int | None,
) -> tuple[Routine | None, Profile | None]:
    routine = request.routine
    profile = request.profile
    if (routine is None or profile is None) and session is not None and user_id is not None:
        row = session.get(UserStateRow, user_id)
        if row is not None:
            if routine is None and row.routine:
                try:
                    routine = Routine.model_validate(row.routine)
                except Exception:
                    routine = None
            if profile is None and row.profile:
                try:
                    profile = Profile.model_validate(row.profile)
                except Exception:
                    profile = None
    return routine, profile


def _handle_routine_doctor(
    request: AiChatRequest,
    session: Session | None,
    *,
    user_id: int | None,
    lang: Lang,
    http_client: httpx.Client | None,
) -> AiChatResponse:
    routine, eff_profile = _load_effective_routine_and_profile(request, session, user_id)
    if routine is None or (not routine.am and not routine.pm):
        return AiChatResponse(
            intent="routine_doctor",
            builder_handoff_url="/builder",
            tools_used=["routine_doctor"],
            reply=T(
                "Mình chưa thấy sản phẩm nào trong **Routine hiện tại** của bạn! "
                "Bạn hãy mở **Routine builder** bên dưới để chọn các chai Sáng/Tối bạn đang dùng rồi bấm lại **Khám Routine**, mình sẽ chấm điểm chi tiết (0–100), soi xung đột hoạt chất và kê đơn chỉnh sửa ngay nhé!",
                "I don't see any products saved in your **current routine** yet! "
                "Open the **Routine builder** below to add your AM/PM products, then click **Routine Doctor** again for a full 0–100 audit, conflict scan, and tailored fixes.",
            ),
        )

    all_ids = list(dict.fromkeys([*routine.am, *routine.pm]))
    catalog_map: dict[str, Product] = {}
    if session is not None:
        catalog_map.update(repository.get_products(session, all_ids))
        if user_id is not None:
            catalog_map.update(user_products.get_for(session, user_id, all_ids))
    else:
        seed = {p.id: p for p in repository.load_seed()}
        catalog_map = {pid: seed[pid] for pid in all_ids if pid in seed}

    clean_am = [pid for pid in routine.am if pid in catalog_map]
    clean_pm = [pid for pid in routine.pm if pid in catalog_map]
    if not clean_am and not clean_pm:
        return AiChatResponse(
            intent="routine_doctor",
            builder_handoff_url="/builder",
            tools_used=["routine_doctor"],
            reply=T(
                "Các sản phẩm trong routine cũ của bạn không còn khớp với danh mục hiện tại. Bạn mở **Routine builder** để cập nhật lại rồi nhờ mình khám lại nhé!",
                "The products in your saved routine are no longer in the catalog. Please refresh them in the **Routine builder** and try again!",
            ),
        )

    clean_routine = Routine(
        am=clean_am,
        pm=clean_pm,
        pm_days={k: v for k, v in routine.pm_days.items() if k in clean_pm},
    )
    score_profile = eff_profile or Profile(skin_type=SkinType.combination)
    res = score_user_routine(score_profile, clean_routine, catalog_map)

    am_names = ", ".join(f"{catalog_map[pid].brand} {repository.localized_name(catalog_map[pid], lang)}" for pid in clean_am) or ("Chưa có" if lang == "vi" else "None")
    pm_names = ", ".join(f"{catalog_map[pid].brand} {repository.localized_name(catalog_map[pid], lang)}" for pid in clean_pm) or ("Chưa có" if lang == "vi" else "None")
    dangers = [iss for iss in res.issues if iss.severity == "danger"]
    warnings = [iss for iss in res.issues if iss.severity == "warning"]
    infos = [iss for iss in res.issues if iss.severity == "info"]
    weak_criteria = sorted(res.criteria, key=lambda c: c.score)[:2]

    fact_lines = [
        f"Overall Score: {res.total}/100 (Grade {res.grade}) | Total Cost: {res.total_cost_vnd:,}đ".replace(",", "."),
        f"AM ({len(clean_am)}): {am_names}",
        f"PM ({len(clean_pm)}): {pm_names}",
        "Criteria: " + "; ".join(f"{c.label}: {c.score}/100" for c in res.criteria),
    ]
    if dangers:
        fact_lines.append("CRITICAL ISSUES (Danger):\n" + "\n".join(f"- {i.message}" + (f" [Fix: {i.fix.label}]" if i.fix else "") for i in dangers))
    if warnings:
        fact_lines.append("WARNINGS:\n" + "\n".join(f"- {i.message}" + (f" [Fix: {i.fix.label}]" if i.fix else "") for i in warnings[:4]))
    if not dangers and not warnings:
        fact_lines.append("No critical conflicts or warnings detected.")

    polished_doc: str | None = None
    if settings.openrouter_api_key and _llm_budget.take(settings.ai_chat_llm_per_day):
        sys_p = (
            "Bạn là **Cica — Bác sĩ khám Routine (Routine Doctor)**. "
            "Dựa ĐÚNG vào kết quả chấm điểm hệ thống bên dưới, hãy viết bản chẩn đoán ngắn gọn (tối đa 220 chữ): "
            "1) Điểm tổng & xếp hạng, 2) Các lỗi xung đột/thiếu bước quan trọng nhất, 3) Đơn chỉnh sửa 2-3 việc cụ thể. "
            "Tuyệt đối KHÔNG bịa thêm sản phẩm hay con số ngoài dữ liệu. Trả lời bằng tiếng Việt."
            if lang == "vi"
            else "You are **Cica — Routine Doctor**. Based STRICTLY on the verified routine score report below, write a concise diagnosis (max 210 words): "
            "1) Overall score & grade, 2) Most important conflicts or gaps, 3) 2-3 actionable fixes. "
            "NEVER invent products or numbers. Answer in English."
        )
        prof_ctx = format_profile_context(eff_profile, lang)
        prompt_parts = [f"USER SKIN PROFILE: {prof_ctx}"] if prof_ctx else []
        prompt_parts.append("VERIFIED ROUTINE SCORE REPORT:\n" + "\n".join(fact_lines))
        polished_doc = _openrouter_chat(sys_p, "\n\n".join(prompt_parts), max_tokens=520, timeout=18.0, client=http_client)

    issue_bullets = [
        f"- {'🔴' if i.severity == 'danger' else '🟡'} {i.message}" + (f" *(Gợi ý sửa: {i.fix.label})*" if i.fix and lang == "vi" else (f" *(Fix: {i.fix.label})*" if i.fix else ""))
        for i in [*dangers, *warnings][:5]
    ]
    if not issue_bullets and infos:
        issue_bullets = [f"- ℹ️ {i.message}" for i in infos[:3]]

    if lang == "vi":
        offline_doc = (
            f"**Kết quả Khám Routine của bạn: {res.total}/100 (Hạng {res.grade})**\n"
            f"- **Buổi sáng ({len(clean_am)} bước):** {am_names}\n"
            f"- **Buổi tối ({len(clean_pm)} bước):** {pm_names}\n"
            + (f"\n**Vấn đề cần xử lý ngay:**\n" + "\n".join(issue_bullets) if issue_bullets else "\n**Chẩn đoán:** Routine của bạn hiện rất cân bằng, không phát hiện xung đột hoạt chất nguy hiểm!")
            + "\n\n**Điểm cần tối ưu thêm:** "
            + ", ".join(f"{c.label} ({c.score}/100)" for c in weak_criteria)
            + "."
        )
    else:
        offline_doc = (
            f"**Routine Doctor Report: {res.total}/100 (Grade {res.grade})**\n"
            f"- **AM ({len(clean_am)} steps):** {am_names}\n"
            f"- **PM ({len(clean_pm)} steps):** {pm_names}\n"
            + (f"\n**Key findings to fix:**\n" + "\n".join(issue_bullets) if issue_bullets else "\n**Diagnosis:** Your routine looks well-balanced with no critical active conflicts!")
            + "\n\n**Lowest-scoring areas:** "
            + ", ".join(f"{c.label} ({c.score}/100)" for c in weak_criteria)
            + "."
        )

    return AiChatResponse(
        intent="routine_doctor",
        reply=polished_doc or offline_doc,
        builder_handoff_url="/builder",
        tools_used=["routine_doctor", "interaction_matrix"],
        llm_used=bool(polished_doc),
    )


def handle_chat(
    request: AiChatRequest,
    session: Session,
    *,
    lang: Lang = "vi",
    auto_lang: bool = False,
    user_id: int | None = None,
    allow_react: bool = True,
    kb: KnowledgeBase | None = None,
    rag: HybridRagStore | None = None,
    http_client: httpx.Client | None = None,
) -> AiChatResponse:
    eff_lang: Lang = detect_message_lang(request.message, fallback=lang) if auto_lang else lang
    with use_lang(eff_lang):
        eff_kb = kb or load_kb()
        resp = _handle_chat_inner(
            request,
            session,
            lang=eff_lang,
            user_id=user_id,
            allow_react=allow_react,
            kb=eff_kb,
            rag=rag,
            http_client=http_client,
        )
        if resp.inline_prompt is None and not resp.hard_stop and not resp.refusal:
            mentioned = detect_actives(request.message)
            resp.inline_prompt = _build_smart_followups(
                resp,
                user_message=request.message,
                mentioned_actives=mentioned,
                kb=eff_kb,
                lang=eff_lang,
                profile=request.profile,
            )
        return resp


def _sse_event(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def stream_chat_events(
    request: AiChatRequest,
    session: Session,
    *,
    lang: Lang = "vi",
    auto_lang: bool = True,
    user_id: int | None = None,
    kb: KnowledgeBase | None = None,
    rag: HybridRagStore | None = None,
    http_client: httpx.Client | None = None,
    chunk_delay_s: float = 0.015,
) -> Iterator[str]:
    """Stream Server-Sent Events for /ai/chat/stream with live ReAct tool status and OpenRouter stream=true."""
    eff_lang: Lang = detect_message_lang(request.message, fallback=lang) if auto_lang else lang
    eff_kb = kb or load_kb()
    eff_rag = rag or get_rag_store()
    yield _sse_event("status", {"stage": "searching", "lang": eff_lang})

    mentioned_raw = detect_actives(request.message)
    mentioned_now, _ = _resolve_followup_context(request.message, request.history, mentioned_raw, eff_kb)
    compound_tools = _detect_compound_tools(request.message, mentioned_now)
    user_history_text = " ".join(t.text for t in request.history if t.role == "user")
    combined_text = f"{user_history_text} {request.message}".strip()
    stop_code, _ = detect_medical_stop(combined_text)

    tried_react = False
    if (
        not stop_code
        and compound_tools
        and not asks_about_ingestion(request.message)
        and settings.openrouter_api_key
        and _llm_budget.take(settings.ai_chat_llm_per_day)
    ):
        import queue as _queue

        tried_react = True
        eff_routine, eff_profile = _load_effective_routine_and_profile(request, session, user_id)
        signals_stream = extract_profile_signals(combined_text)
        eff_barrier_s = request.has_barrier_damage or bool(signals_stream.get("has_barrier_damage"))
        eff_fungal_s = request.has_fungal_acne or bool(signals_stream.get("has_fungal_acne"))
        ev_queue: _queue.Queue[tuple[str, Any]] = _queue.Queue()

        def _run_worker() -> None:
            try:
                res_inner = run_react_agent(
                    request.message,
                    session=session,
                    kb=eff_kb,
                    rag=eff_rag,
                    profile=eff_profile,
                    routine=eff_routine,
                    profile_context=format_profile_context(eff_profile, eff_lang),
                    history_turns=[(t.role, t.text) for t in request.history],
                    lang=eff_lang,
                    http_client=http_client,
                    on_tool_call=lambda tool_name: ev_queue.put(("tool", tool_name)),
                    user_id=user_id,
                    has_barrier_damage=eff_barrier_s,
                    has_fungal_acne=eff_fungal_s,
                )
                ev_queue.put(("done", res_inner))
            except Exception as exc:
                log.warning("ReAct streaming worker failed: %s", exc)
                ev_queue.put(("done", None))

        worker = threading.Thread(target=_run_worker, daemon=True)
        worker.start()
        agent_res = None
        while True:
            kind, payload = ev_queue.get()
            if kind == "tool":
                yield _sse_event("status", {"stage": "tool_call", "tool": payload, "lang": eff_lang})
            else:
                agent_res = payload
                break
        worker.join(timeout=1.0)
        if agent_res is not None and agent_res.state.tools_used:
            yield _sse_event("status", {"stage": "generating", "lang": eff_lang})
            streamed_reply = ""
            if agent_res.reply:
                streamed_reply = _sanitize_llm_output(agent_res.reply) or ""
                if streamed_reply:
                    toks = re.findall(r"\S+\s*", streamed_reply)
                    for i in range(0, len(toks), 3):
                        piece = "".join(toks[i : i + 3])
                        if piece:
                            yield _sse_event("delta", {"text": piece})
                            if chunk_delay_s > 0:
                                time.sleep(chunk_delay_s)
            else:
                chunks: list[str] = []
                for tok in _openrouter_chat_stream(agent_res.messages, client=http_client):
                    chunks.append(tok)
                    yield _sse_event("delta", {"text": tok})
                streamed_reply = _sanitize_llm_output("".join(chunks)) or ""

            if streamed_reply and agent_res.state.allowed_citations:
                streamed_reply = _keep_known_citations(streamed_reply, agent_res.state.allowed_citations) or ""
            if streamed_reply:
                cites_out = [_build_citation(h) for h in agent_res.state.rag_hits]
                inters_out = [InteractionFactOut(**f) for f in agent_res.state.interactions]
                prods_out = [AiProductCardOut(**c) for c in agent_res.state.products]
                resp = AiChatResponse(
                    intent="multi_tool_agent",
                    reply=streamed_reply,
                    interactions=inters_out,
                    citations=cites_out,
                    products=prods_out,
                    builder_handoff_url="/builder" if prods_out else None,
                    tools_used=agent_res.state.tools_used,
                    llm_used=True,
                )
                resp.inline_prompt = _build_smart_followups(
                    resp,
                    user_message=request.message,
                    mentioned_actives=mentioned_now,
                    kb=eff_kb,
                    lang=eff_lang,
                    profile=eff_profile,
                )
                yield _sse_event("done", resp.model_dump())
                return

    signals_now = extract_profile_signals(request.message)
    if (
        not stop_code
        and classify_intent(request.message, mentioned_now, signals_now) == "chitchat"
        and settings.openrouter_api_key
        and _llm_budget.take(settings.ai_chat_llm_per_day)
    ):
        yield _sse_event("status", {"stage": "generating", "lang": eff_lang})
        cat_cnt = _catalog_count(session)
        sys_chat = (
            "Bạn tên là **Cica** — trợ lý AI tư vấn skincare thân thiện, ngắn gọn (1–2 câu). "
            f"Chỉ khi được hỏi khả năng mới tóm tắt hỗ trợ 55 hoạt chất, {cat_cnt} sản phẩm Full INCI và Skin Quiz. Trả lời bằng tiếng Việt."
            if eff_lang == "vi"
            else "You are **Cica**, a warm, concise AI skincare assistant (1-2 sentences). Answer in English."
        )
        msgs = [{"role": "system", "content": sys_chat}]
        for t in request.history[-4:]:
            msgs.append({"role": t.role, "content": t.text[:180]})
        msgs.append({"role": "user", "content": request.message})
        acc: list[str] = []
        stream_meta: dict[str, Any] = {}
        for tok in _openrouter_chat_stream(
            msgs, max_tokens=260, temperature=0.7, timeout=12.0, client=http_client, meta=stream_meta
        ):
            acc.append(tok)
            yield _sse_event("delta", {"text": tok})
        cleaned = _sanitize_llm_output("".join(acc))
        if stream_meta.get("finish_reason") == "length":
            log.warning("OpenRouter chitchat stream truncated (finish_reason=length); falling back")
            cleaned = None
        if cleaned:
            yield _sse_event("done", AiChatResponse(intent="chitchat", reply=cleaned, llm_used=True).model_dump())
            return

    response = handle_chat(
        request,
        session,
        lang=eff_lang,
        auto_lang=False,
        user_id=user_id,
        allow_react=not tried_react,
        kb=eff_kb,
        rag=eff_rag,
        http_client=http_client,
    )
    yield _sse_event("status", {"stage": "generating", "lang": eff_lang})
    tokens = re.findall(r"\S+\s*", response.reply)
    step = 4 if len(tokens) > 40 else 2
    for i in range(0, len(tokens), step):
        piece = "".join(tokens[i : i + step])
        if piece:
            yield _sse_event("delta", {"text": piece})
            if chunk_delay_s > 0:
                time.sleep(chunk_delay_s)
    yield _sse_event("done", response.model_dump())


_AGENT_SHOP_VERBS = (
    "goi y", "tim ", "de xuat", "mua ", "recommend", "suggest", "find ", "chon giup", "chon cho",
)
_AGENT_PRODUCT_NOUNS = (
    "sua rua mat", "srm", "kem duong", "kem chong nang", "kcn", "serum", "toner", "cham mun",
    "tay trang", "mat na", "san pham", "chai ", "cleanser", "moisturizer", "sunscreen", "cream", "gel",
)
_AGENT_KNOWLEDGE_CUES = (
    "bong rat", "bong troc", "kich ung", "day mun", "purging", "breakout", "hang rao", "barrier",
    "ton thuong", "cach phuc hoi", "cach xu ly", "von cuc", "thu tu", "nhu hoa", "skin cycling",
    "tai sao", "vi sao", "phan biet", "how to", "why does", "repair", "irritation", "layering",
    "burning", "stinging", "bi do", "bi rat", "cham chich",
)
_AGENT_SHOP_CLAUSE_RE = re.compile(
    r"\b((?:gợi\s+ý|goi\s+y|tìm|tim|đề\s+xuất|de\s+xuat|chọn\s+giúp|chon\s+giup|recommend|suggest|find)\b.+)$",
    re.IGNORECASE,
)


def _detect_compound_tools(message: str, mentioned_now: list[int]) -> list[str]:
    """Detect when a single user message requires >= 2 distinct tools in parallel."""
    from .ml_dupe_finder import is_dupe_query

    folded = fold_vietnamese(message)
    tools: list[str] = []

    if _is_routine_doctor_query(message):
        tools.append("routine_doctor")

    wants_interaction = len(mentioned_now) >= 2 and has_cue(INTERACTION_CUES, folded)
    if wants_interaction:
        tools.append("interaction_matrix")

    wants_knowledge = any(cue in folded for cue in _AGENT_KNOWLEDGE_CUES)
    # Hypothetical side-effect question about combining two actives ('Dùng BHA chung với BPO có dễ gây bong tróc kích ứng không?')
    # is a single pairwise interaction question, not a multi-tool compound query (unlike 'Da mình đang bong rát ... và gợi ý ...').
    if (
        wants_interaction
        and wants_knowledge
        and re.search(r"\bco\s+(?:de\s+)?gay\b", folded)
        and not has_cue(["dang bong", "dang bi", "cach phuc hoi", "cach xu ly", "tai sao", "vi sao"], folded)
    ):
        wants_knowledge = False
    if wants_knowledge:
        tools.append("pubmed_rag")

    # Past purchases ('mới mua', 'ms mua', 'vừa mua', 'đã mua') describe ownership, not a shopping request.
    folded_for_shop = re.sub(r"\b(?:moi|ms|vua|da|tung)\s+mua\b", " ", folded)
    has_shop_verb = any(v in folded_for_shop for v in _AGENT_SHOP_VERBS)
    has_prod_noun = any(n in folded for n in _AGENT_PRODUCT_NOUNS)
    has_budget = bool(re.search(r"\b\d+\s*(?:k|tr|trieu|nghin|ngan)\b|\b(?:duoi|under|tam|khoang)\s+\d", folded))
    wants_product = (has_shop_verb and (has_prod_noun or has_budget)) or is_dupe_query(folded)
    if wants_product:
        tools.append("product_catalog")

    return tools if len(tools) >= 2 else []


def _extract_product_subquery(message: str) -> str:
    """Isolate the shopping/dupe clause of a compound query so unrelated actives don't pollute product search."""
    from .ml_dupe_finder import is_dupe_query

    folded = fold_vietnamese(message)
    if is_dupe_query(folded):
        # Split off trailing interaction/knowledge clause ('... và cho biết BHA dùng chung với ...')
        head = re.split(
            r"\b(?:và\s+cho\s+biết|va\s+cho\s+biet|và\s+hỏi|va\s+hoi|và\s+dùng\s+chung|va\s+dung\s+chung|and\s+(?:tell|can|check))\b",
            message,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip(" ,.;:?")
        if len(head) >= 8:
            return head
    m = _AGENT_SHOP_CLAUSE_RE.search(message)
    if m and len(m.group(1).strip()) >= 8:
        return m.group(1).strip()
    return message


def _polish_multi_tool_with_openrouter(
    user_message: str,
    combined_tool_facts: str,
    lang: Lang,
    *,
    profile_context: str | None = None,
    allowed_citations: set[str] | None = None,
    history: list[ChatTurn] | None = None,
    client: httpx.Client | None = None,
) -> str | None:
    sys_prompt = (
        "Bạn là **Cica** — trợ lý AI đa công cụ (Multi-Tool Agent) tư vấn skincare chuẩn khoa học, ngắn gọn (tối đa 250 chữ). "
        "QUY TẮC CỨNG:\n"
        "- Tổng hợp mạch lạc kết quả từ TẤT CẢ công cụ đã chạy bên dưới (Tương khắc 55×55, Tài liệu PubMed RAG, Kho sản phẩm 978 SKU) thành 1 câu trả lời duy nhất, chia ý rõ ràng.\n"
        "- Chỉ dùng ĐÚNG dữ kiện, mã trích dẫn [KB-...]/[PAIR-55x55], tên sản phẩm và giá có trong DỮ LIỆU CÔNG CỤ bên dưới. Tuyệt đối KHÔNG bịa thêm thương hiệu, giá bán hay mã trích dẫn.\n"
        "- Nếu có HỒ SƠ DA (Skin Quiz), nhấn mạnh lưu ý phù hợp với loại da, độ nhạy cảm và chất cần tránh của họ.\n"
        "- KHÔNG kê thuốc kê đơn. Trả lời bằng tiếng Việt."
        if lang == "vi"
        else "You are **Cica**, a concise multi-tool skincare AI agent (max 240 words). STRICT RULES:\n"
        "- Synthesize ALL tool outputs below (55x55 Interaction Matrix, PubMed RAG documents, Live 978-SKU catalog) into ONE clear, structured answer.\n"
        "- Use ONLY verified facts, [doc_id] citations, product names, and prices from the TOOL OUTPUTS below. NEVER invent brands, prices, or citations.\n"
        "- Tailor advice to the USER SKIN PROFILE if provided. NEVER prescribe Rx drugs. Answer in English."
    )
    parts: list[str] = []
    if profile_context:
        parts.append(f"USER SKIN PROFILE (Skin Quiz):\n{profile_context}")
    if history:
        recent = "\n".join(f"{t.role}: {t.text[:180]}" for t in history[-4:])
        parts.append(f"Recent conversation:\n{recent}")
    parts.append(f"User compound question:\n{user_message}")
    parts.append(f"VERIFIED TOOL OUTPUTS:\n{combined_tool_facts}")
    out = _openrouter_chat(sys_prompt, "\n\n".join(parts), max_tokens=620, timeout=22.0, client=client)
    if out and allowed_citations is not None:
        out = _keep_known_citations(out, allowed_citations) or None
    return out


def _handle_chat_inner(
    request: AiChatRequest,
    session: Session,
    *,
    lang: Lang = "vi",
    user_id: int | None = None,
    allow_react: bool = True,
    kb: KnowledgeBase | None = None,
    rag: HybridRagStore | None = None,
    http_client: httpx.Client | None = None,
) -> AiChatResponse:
    kb = kb or load_kb()
    rag = rag or get_rag_store()
    catalog_count = _catalog_count(session)
    eff_routine_global, eff_profile_global = _load_effective_routine_and_profile(request, session, user_id)

    user_history_text = " ".join(t.text for t in request.history if t.role == "user")
    combined_text = f"{user_history_text} {request.message}".strip()

    # 1. Layer 1 Hard Safety Guardrail across BOTH current message AND conversation history!
    stop_code, stop_msg = detect_medical_stop(combined_text)
    if stop_code and is_ambiguous_medical_stop(combined_text):
        # Verify borderline hypothetical / past-resolved / third-person hits with Mini LLM Router
        # (fail-safe: keeps hard_stop=True when offline or uncertain).
        if not verify_medical_stop_with_llm(combined_text, stop_code, client=http_client):
            stop_code, stop_msg = None, None
    if stop_code:
        return AiChatResponse(
            intent="medical_stop",
            reply=stop_msg
            if lang == "vi"
            else (
                "A mole or spot that grows, bleeds, changes colour, itches or has ragged edges needs a dermatologist "
                "soon; cosmetics cannot treat it. Please book an appointment."
                if stop_code == "HARD_STOP_LESION"
                else "This situation (pregnancy/breastfeeding, severe cystic acne, or an active dermatological condition) "
                "is outside cosmetic skincare advice. Please consult a dermatologist directly."
            ),
            hard_stop=True,
        )

    mentioned_raw = detect_actives(request.message)

    # The person's own products (added by hand or from a label photo): list them on request, and read
    # a product named in the message as the actives found in it, the same analysis the builder uses.
    own = user_products.list_for(session, user_id) if session is not None and user_id is not None else []
    if own_products.asks_for_list(request.message):
        return AiChatResponse(intent="own_products", reply=own_products.list_reply(own))
    own_named = own_products.named_in(request.message, own)
    own_pinned: list[str] = []
    if own_named:
        if mentioned_raw:
            # 'Kem Mây Hồng dùng chung với retinol được không?' -> the pair check of its actives.
            mentioned_raw = mentioned_raw + [i for i in own_products.table_ids(own_named) if i not in mentioned_raw]
        else:
            # 'Kem Mây Hồng có hợp da nhạy cảm không?' -> a review of that very product.
            own_pinned = [p.id for p in own_named]

    mentioned_now, rag_query = _resolve_followup_context(request.message, request.history, mentioned_raw, kb)
    signals_now = extract_profile_signals(request.message)
    # Actionable climate-skincare queries ("Thời tiết nóng ẩm thì cần làm gì cậu") map to seasonal routine KB,
    # whereas casual weather remarks ("Thời tiết Sài Gòn nóng ẩm quá") stay untouched and refuse as out-of-corpus.
    if (
        signals_now.get("weather")
        and not mentioned_now
        and re.search(
            r"\b(?:can lam gi|nen lam gi|lam gi|dung gi|boi gi|thoa gi|cham soc|cham da|routine|skincare|what should i do)\b",
            fold_vietnamese(request.message),
        )
    ):
        rag_query = f"{rag_query} dieu chinh routine cham soc da theo mua khi hau"
    intent = classify_intent(request.message, mentioned_now, signals_now)

    offer_accepted = _resolve_offer_acceptance(request.message, request.history, kb)
    if offer_accepted is not None:
        intent, mentioned_now, rag_query = offer_accepted

    product_followup = followup.resolve_product_followup(request.message, request.history, intent, session)
    product_followup_query = product_followup.query if product_followup else None
    if product_followup is None and intent != "product_handoff":
        # Older cue-based carry-over, for phrasings the context resolver does not cover.
        product_followup_query = _resolve_product_followup(request.message, request.history, intent)
    if product_followup_query is not None or own_pinned:
        intent = "product_handoff"

    routine_on = settings.ai_routine_builder_enabled
    llm_pinned_ids: list[str] = []
    llm_forced_single_intent = False
    if (
        offer_accepted is None
        and not own_pinned
        and should_invoke_llm_router(
            message=request.message,
            history=request.history,
            rule_intent=intent,
            routine_on=routine_on,
            mentioned_actives=mentioned_now,
        )
    ):
        last_shown_ids = next(
            (list(t.product_ids) for t in reversed(request.history) if t.role == "assistant" and t.product_ids),
            [],
        )
        decision = route_with_llm(
            message=request.message,
            history=request.history,
            rule_intent=intent,
            last_product_count=len(last_shown_ids),
            client=http_client,
        )
        if decision is not None:
            if decision.intent == "out_of_scope":
                return AiChatResponse(
                    intent="knowledge_qa",
                    refusal=True,
                    reply=T(
                        "Xin lỗi bạn, câu hỏi này nằm ngoài phạm vi **kho kiến thức chăm sóc da chuẩn khoa học** của hệ thống (hoặc chưa có tài liệu đối chiếu đủ tin cậy).\n\n"
                        "Bạn có thể hỏi mình về: *cơ chế & tương khắc 55 hoạt chất, phân biệt đẩy mụn/kích ứng, các loại mụn/thâm PIE-PIH, giải mã thành phần INCI, hoặc tìm kiếm & review "
                        f"{catalog_count} sản phẩm* nhé!",
                        "I don't have enough verified information in my skincare knowledge base to answer that reliably. "
                        f"Feel free to ask about skincare actives, ingredient interactions, purging vs. irritation, INCI flags, or searching/auditing our {catalog_count}-SKU product catalog!",
                    ),
                )
            if decision.intent == "product_handoff":
                intent = "product_handoff"
                if decision.pin_index is not None and 0 <= decision.pin_index < len(last_shown_ids):
                    llm_pinned_ids = [last_shown_ids[decision.pin_index]]
                    product_followup_query = f"review {request.message}"
                elif decision.product_query:
                    product_followup = None
                    product_followup_query = decision.product_query
            elif decision.intent == "interaction_qa" and len(mentioned_now) >= 2:
                intent = "interaction_qa"
                llm_forced_single_intent = True
                product_followup = None
                product_followup_query = None
            elif decision.intent == "knowledge_qa":
                intent = "knowledge_qa"
                llm_forced_single_intent = True
                product_followup = None
                product_followup_query = None
                if decision.search_query:
                    rag_query = decision.search_query
            elif decision.intent in ("compare_qa", "active_qa", "routine_advisory"):
                intent = decision.intent
                product_followup = None
                product_followup_query = None

    # Multi-turn continuity: if user just replied to an inline_prompt with only skin_type/goal, keep in routine_advisory
    # (only while the routine builder can answer; otherwise the reply would be a dead end).
    if routine_on and request.history and any(k in signals_now for k in ("skin_type", "goals")) and intent not in ("interaction_qa", "compare_qa", "product_handoff"):
        last_asst = next((t.text for t in reversed(request.history) if t.role == "assistant"), "")
        if "loại da" in last_asst.lower() or "mục tiêu" in last_asst.lower() or "skin type" in last_asst.lower():
            intent = "routine_advisory"

    # 2. Skin Quiz intent -> Open interactive 6-step Skin Quiz modal directly (no RAG!)
    if intent == "skin_quiz":
        return AiChatResponse(
            intent="skin_quiz",
            reply=T(
                "Okee, mình mở **Skin Quiz 6 bước (~1 phút)** ngay cho bạn nhé! Quiz dùng chung hồ sơ da của bạn: loại da, độ nhạy cảm, mối lo, kinh nghiệm, ngân sách & dị ứng.",
                "Sure! Opening the **6-step Skin Quiz (~1 min)** for you now. It updates your skin profile: skin type, sensitivity, concerns, experience, budget & allergies.",
            ),
            inline_prompt=InlinePrompt(
                question=T("Bấm nút bên dưới nếu bảng Quiz chưa tự mở:", "Click below if the quiz modal didn't open:"),
                field="open_skin_quiz",
                options=[
                    InlineChoice(
                        label=T("Mở Skin Quiz (6 bước)", "Open Skin Quiz (6 steps)"),
                        value="__OPEN_SKIN_QUIZ__",
                    )
                ],
            ),
        )

    # 2-bis. Routine Doctor -> Audit user's current AM/PM routine (only when NOT a compound multi-tool query)
    compound_tools = [] if llm_forced_single_intent else _detect_compound_tools(request.message, mentioned_now)
    if _is_routine_doctor_query(request.message) and not compound_tools:
        return _handle_routine_doctor(
            request,
            session,
            user_id=user_id,
            lang=lang,
            http_client=http_client,
        )

    # 2A. Chitchat / Greetings / Bot Identity & Small Talk -> Direct LLM (no RAG call, no false refusal!)
    if intent == "chitchat":
        llm_ok = bool(settings.openrouter_api_key) and _llm_budget.take(settings.ai_chat_llm_per_day)
        direct = (
            _chitchat_with_openrouter(
                request.message, lang, catalog_count=catalog_count, history=request.history, client=http_client
            )
            if llm_ok
            else None
        )
        folded_msg = fold_vietnamese(request.message)
        if any(k in folded_msg for k in ("cam on", "thank", "tks", "da hieu", "hieu roi")):
            fallback_chat = T(
                "Không có gì đâu bạn! Cica lúc nào cũng sẵn sàng — nếu còn thắc mắc thêm về hoạt chất, cách phối hợp hay sản phẩm, cứ nhắn mình nhé.",
                "You're very welcome! Cica is always happy to help — ask anytime about actives, layering, or products.",
            )
        elif any(k in folded_msg for k in ("tam biet", "bye", "goodbye")):
            fallback_chat = T(
                "Tạm biệt bạn nhé! Chúc bạn chăm da thật đều và êm dịu mỗi ngày.",
                "Goodbye! Wishing you calm, healthy skin every day.",
            )
        elif any(k in folded_msg for k in ("lam duoc", "chuc nang", "huong dan", "what can you do")):
            fallback_chat = T(
                "Mình là **Cica** — trợ lý skincare AI. Bạn có thể hỏi mình bất cứ điều gì về:\n"
                "- **Kiến thức & So sánh 55 hoạt chất** *(Retinol vs Retinal, AHA/BHA, tương khắc dùng chung)*\n"
                f"- **Tìm kiếm & Review Full INCI {catalog_count} sản phẩm** *(lọc theo loại da, giá, dị ứng & so sánh 2 chai)*\n"
                "- **Skin Quiz 6 bước & Xử lý sự cố** *(đẩy mụn vs kích ứng, dị ứng mỹ phẩm, thứ tự thoa, chống nắng)* nhé!",
                f"I'm **Cica**, your skincare AI assistant. Ask me about **55 actives & conflicts**, **searching or auditing our {catalog_count}-product catalog by Full INCI**, **troubleshooting (purging, pilling, barrier repair)**, or take the **6-step Skin Quiz**!",
            )
        elif re.search(r"\b(?:ten|your name|la ai|who are you|co phai ai|co phai bot|nguoi hay may)\b", folded_msg):
            fallback_chat = T(
                "Mình là **Cica** — trợ lý skincare AI đồng hành cùng bạn đây! Hôm nay bạn muốn tìm hiểu về hoạt chất, soi thành phần sản phẩm hay chăm sóc vấn đề da nào nè?",
                "I'm **Cica** — your AI skincare buddy! Would you like to check an active, audit a product's Full INCI, or ask about a skin concern today?",
            )
        elif any(k in folded_msg for k in ("khoe khong", "how are you", "hom nay", "dang lam gi", "how's it going", "what are you doing")):
            fallback_chat = T(
                "Cica lúc nào cũng khỏe và sẵn sàng nghe bạn kể chuyện skincare đây! Da dạo này của bạn thế nào rồi?",
                "Cica is doing great and ready to help with anything skincare! How has your skin been lately?",
            )
        elif any(k in folded_msg for k in ("giup ", "hoi chut", "hoi ti", "help me", "can you help", "can i ask")):
            fallback_chat = T(
                "Có chứ, bạn cứ hỏi tự nhiên nha! Bạn đang băn khoăn về sản phẩm, thành phần hay tình trạng da nào?",
                "Of course! What would you like to ask — a product, an ingredient, or a skin concern?",
            )
        else:
            fallback_chat = T(
                "Chào bạn! Mình là **Cica** đây — hôm nay bạn muốn hỏi gì về skincare hoặc soi sản phẩm nào không?",
                "Hey there! I'm **Cica** — what skincare question or product would you like to look into today?",
            )
        return AiChatResponse(
            intent="chitchat",
            reply=direct or fallback_chat,
            llm_used=bool(direct),
        )

    # 2A-bis. Multi-Tool Agent Orchestrator (Native OpenRouter ReAct loop first, deterministic parallel fallback)
    if compound_tools and not asks_about_ingestion(request.message):
        eff_routine_a, eff_profile_a = _load_effective_routine_and_profile(request, session, user_id)
        profile_ctx_agent = format_profile_context(eff_profile_a, lang)
        signals_hist_all = extract_profile_signals(combined_text) if request.history else signals_now
        eff_barrier_agent = request.has_barrier_damage or bool(
            signals_now.get("has_barrier_damage") or signals_hist_all.get("has_barrier_damage")
        )
        eff_fungal_agent = request.has_fungal_acne or bool(
            signals_now.get("has_fungal_acne") or signals_hist_all.get("has_fungal_acne")
        )
        if allow_react and settings.openrouter_api_key and _llm_budget.take(settings.ai_chat_llm_per_day):
            agent_res = run_react_agent(
                request.message,
                session=session,
                kb=kb,
                rag=rag,
                profile=eff_profile_a,
                routine=eff_routine_a,
                profile_context=profile_ctx_agent,
                history_turns=[(t.role, t.text) for t in request.history],
                lang=lang,
                http_client=http_client,
                user_id=user_id,
                has_barrier_damage=eff_barrier_agent,
                has_fungal_acne=eff_fungal_agent,
            )
            if agent_res is not None and agent_res.state.tools_used:
                react_reply = _sanitize_llm_output(agent_res.reply) if agent_res.reply else None
                if react_reply and agent_res.state.allowed_citations:
                    react_reply = _keep_known_citations(react_reply, agent_res.state.allowed_citations) or None
                if react_reply and agent_res.state.products and agent_res.state.product_grounded_facts and session is not None:
                    if not _product_answer_is_grounded(
                        react_reply,
                        agent_res.state.product_grounded_facts,
                        request.message,
                        list(session.scalars(select(ProductRow.brand).distinct())),
                    ):
                        react_reply = None
                if react_reply:
                    prods_react = [AiProductCardOut(**c) for c in agent_res.state.products]
                    return AiChatResponse(
                        intent="multi_tool_agent",
                        reply=react_reply,
                        interactions=[InteractionFactOut(**f) for f in agent_res.state.interactions],
                        citations=[_build_citation(h) for h in agent_res.state.rag_hits],
                        products=prods_react,
                        builder_handoff_url="/builder" if prods_react else None,
                        tools_used=agent_res.state.tools_used,
                        llm_used=True,
                    )

        tools_ran: list[str] = []
        fact_blocks: list[str] = []
        offline_sections: list[str] = []
        allowed_cites: set[str] = set()
        interactions_out: list[InteractionFactOut] = []
        citations_out: list[CitationOut] = []
        products_out: list[AiProductCardOut] = []
        prod_grounded_facts = ""

        # Tool 0: Routine Doctor (when compound query combines routine audit + shopping/dupe/interaction)
        if "routine_doctor" in compound_tools:
            doc_resp = _handle_routine_doctor(
                request,
                session,
                user_id=user_id,
                lang=lang,
                http_client=None,
            )
            tools_ran.append("routine_doctor")
            fact_blocks.append(f"### TOOL 0 — ROUTINE DOCTOR AUDIT\n{doc_resp.reply}")
            offline_sections.append(doc_resp.reply)

        # Tool 1: 55x55 Interaction Matrix
        if "interaction_matrix" in compound_tools and len(mentioned_now) >= 2:
            facts = lookup_interactions(mentioned_now, kb, lang=lang)
            if facts:
                tools_ran.append("interaction_matrix")
                shown_facts = [_public_fact(f) for f in facts]
                interactions_out = [InteractionFactOut(**f) for f in shown_facts]
                citations_out.extend(_build_pair_citations(shown_facts))
                allowed_cites.update({"PAIR-55x55", "MATRIX-55x55"})
                inter_txt = "\n".join(
                    f"[PAIR-55x55] {f['active_a']} + {f['active_b']} -> [{f['level']}]: {f['guide']} ({f['mechanism']})"
                    for f in facts[:3]
                )
                fact_blocks.append(f"### TOOL 1 — 55x55 INTERACTION MATRIX\n{inter_txt}")
                offline_sections.append(
                    (f"**1. Kiểm tra tương khắc hoạt chất:**\n" if lang == "vi" else "**1. Active Interaction Check:**\n")
                    + "\n".join(f"- **{f['active_a']} + {f['active_b']}** (*{f['level']}*): {f['guide']}" for f in facts[:2])
                )

        # Tool 2: 7-Layer Hybrid PubMed RAG + Cross-Encoder Rerank
        if "pubmed_rag" in compound_tools:
            doc_types_a = infer_doc_types(rag_query, "knowledge_qa", mentioned_now)
            cand_k_a = 12 if resolve_rerank_provider() in ("cohere", "jina", "openrouter") else 8
            use_dense_a = bool(settings.openrouter_api_key and settings.ai_embedding_model)
            s_res = rag.search(rag_query, top_k=cand_k_a, doc_types=doc_types_a, use_dense=use_dense_a, client=http_client)
            kb_hits = [h for h in (s_res["hits"] if s_res["sufficient_evidence"] else []) if not h["base_doc_id"].startswith("ACT-")]
            if kb_hits:
                prov = resolve_rerank_provider()
                if prov in ("cohere", "jina", "openrouter") and len(kb_hits) > 1 and not is_unaccented_or_teencode_vi(request.message):
                    kb_hits, _ = cross_encoder_rerank(rag_query, kb_hits, top_n=2, client=http_client)
                else:
                    kb_hits = kb_hits[:2]
                tools_ran.append("pubmed_rag")
                kb_cites = [_build_citation(h) for h in kb_hits]
                citations_out.extend(kb_cites)
                allowed_cites.update(c.doc_id for c in kb_cites)
                rag_txt = "\n\n".join(f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in kb_hits)
                fact_blocks.append(f"### TOOL 2 — VERIFIED PUBMED RAG DOCUMENTS\n{rag_txt}")
                top_h = kb_hits[0]
                offline_sections.append(
                    (f"**2. Hướng dẫn khoa học [{top_h['doc_id']}]:**\n" if lang == "vi" else f"**2. PubMed-backed Guidance [{top_h['doc_id']}]:**\n")
                    + _trim_excerpt(_plain_section(top_h.get("body") or top_h["content"]), limit=360)
                )

        # Tool 3: Live 978-SKU Product Catalog Search (focused on shopping clause + Skin Quiz profile)
        if "product_catalog" in compound_tools:
            signals_hist_a = extract_profile_signals(combined_text) if request.history else signals_now
            eff_barrier_a = request.has_barrier_damage or bool(
                signals_now.get("has_barrier_damage") or signals_hist_a.get("has_barrier_damage")
            )
            eff_fungal_a = request.has_fungal_acne or bool(
                signals_now.get("has_fungal_acne") or signals_hist_a.get("has_fungal_acne")
            )
            prod_subq = _extract_product_subquery(request.message)
            prod_res_a = handle_product_query(
                prod_subq,
                session,
                profile=eff_profile_a,
                user_id=user_id,
                has_barrier_damage=eff_barrier_a,
                has_fungal_acne=eff_fungal_a,
                lang=lang,
                http_client=http_client,
            )
            cards_a = [AiProductCardOut(**c) for c in prod_res_a.get("products", [])]
            if cards_a:
                if prod_res_a.get("mode") == "ml_dupe_finder":
                    tools_ran.append("ml_dupe_finder")
                tools_ran.append("product_catalog")
                products_out = cards_a
                prod_grounded_facts = prod_res_a.get("grounded_facts", "")
                fact_blocks.append(f"### TOOL 3 — VERIFIED LIVE CATALOG PRODUCTS\n{prod_grounded_facts}")
                prod_lines = "\n".join(
                    f"- **{p.brand} {p.name}** ({f'{p.price_vnd:,}đ'.replace(',', '.') if p.price_vnd else 'N/A'})"
                    for p in cards_a[:3]
                )
                offline_sections.append(
                    (f"**3. Gợi ý sản phẩm phù hợp ({len(cards_a)} SKU):**\n" if lang == "vi" else f"**3. Matching Products ({len(cards_a)} SKUs):**\n")
                    + prod_lines
                )

        if len(tools_ran) >= 2:
            polished_multi: str | None = None
            if settings.openrouter_api_key and _llm_budget.take(settings.ai_chat_llm_per_day):
                cand_reply = _polish_multi_tool_with_openrouter(
                    request.message,
                    "\n\n".join(fact_blocks),
                    lang,
                    profile_context=profile_ctx_agent or None,
                    allowed_citations=allowed_cites or None,
                    history=request.history,
                    client=http_client,
                )
                if cand_reply and products_out and prod_grounded_facts and session is not None:
                    if not _product_answer_is_grounded(
                        cand_reply,
                        prod_grounded_facts,
                        request.message,
                        list(session.scalars(select(ProductRow.brand).distinct())),
                    ):
                        log.warning("Multi-tool answer named an ungrounded price/brand; using structured fallback.")
                        cand_reply = None
                polished_multi = cand_reply

            offline_multi = "\n\n".join(offline_sections)
            if not polished_multi and request.profile is not None:
                offline_multi += _profile_offline_tailor_note(request.profile, mentioned_now, lang)
            return AiChatResponse(
                intent="multi_tool_agent",
                reply=polished_multi or offline_multi,
                interactions=interactions_out,
                citations=citations_out,
                products=products_out,
                builder_handoff_url="/builder" if products_out else None,
                tools_used=tools_ran,
                llm_used=bool(polished_multi),
            )

    # 2B. Live 978-SKU Product Search, Full-INCI Audit & Comparison (Cách 1 + Cách 3)
    if intent == "product_handoff":
        signals_hist = extract_profile_signals(combined_text) if request.history else signals_now
        eff_barrier = request.has_barrier_damage or bool(signals_now.get("has_barrier_damage") or signals_hist.get("has_barrier_damage"))
        eff_fungal = request.has_fungal_acne or bool(signals_now.get("has_fungal_acne") or signals_hist.get("has_fungal_acne"))
        if offer_accepted is not None and offer_accepted[0] == "product_handoff":
            effective_prod_query = rag_query
        elif product_followup_query:
            effective_prod_query = product_followup_query
        elif not mentioned_raw and mentioned_now:
            carried_names = " ".join(re.sub(r"^#\d+\s+", "", kb.names[a]) for a in mentioned_now[:2])
            effective_prod_query = f"{carried_names} {request.message}".strip()
        else:
            effective_prod_query = request.message
        prod_res = handle_product_query(
            effective_prod_query,
            session,
            profile=eff_profile_global,
            user_id=user_id,
            has_barrier_damage=eff_barrier,
            has_fungal_acne=eff_fungal,
            lang=lang,
            http_client=http_client,
            pinned_product_ids=llm_pinned_ids or (product_followup.pinned_ids if product_followup else None) or own_pinned or None,
        )
        cards_out = [AiProductCardOut(**c) for c in prod_res.get("products", [])]
        profile_ctx_prod = format_profile_context(eff_profile_global, lang)
        polished_prod: str | None = None
        if cards_out and prod_res.get("grounded_facts"):
            llm_ok_prod = bool(settings.openrouter_api_key) and _llm_budget.take(settings.ai_chat_llm_per_day)
            if llm_ok_prod:
                polished_prod = _polish_product_answer_with_openrouter(
                    request.message,
                    prod_res["grounded_facts"],
                    lang,
                    profile_context=profile_ctx_prod or None,
                    history=request.history,
                    client=http_client,
                )
                if polished_prod and not _product_answer_is_grounded(
                    polished_prod,
                    f"{prod_res['grounded_facts']}\n{profile_ctx_prod}",
                    request.message,
                    list(session.scalars(select(ProductRow.brand).distinct())),
                ):
                    log.warning("Product answer named a price or brand outside the catalog facts; using the template.")
                    polished_prod = None
                elif polished_prod and len(cards_out) > 1:
                    # Keep product cards aligned with the exact products highlighted in polished_prod
                    reply_f = fold_vietnamese(polished_prod)
                    mentioned = [c for c in cards_out if fold_vietnamese(c.name.split("(")[0].strip()) in reply_f]
                    if mentioned:
                        mentioned_ids = {c.id for c in mentioned}
                        cards_out = [*mentioned, *(c for c in cards_out if c.id not in mentioned_ids)]
        return AiChatResponse(
            intent="product_handoff",
            builder_handoff_url="/builder",
            products=cards_out,
            tools_used=["ml_dupe_finder", "product_catalog"] if prod_res.get("mode") == "ml_dupe_finder" else [],
            reply=polished_prod or prod_res.get("fallback_reply") or T(
                "Bạn mở thẳng **Routine builder** hoặc trang **Sản phẩm** để kiểm tra Full INCI và lọc sản phẩm phù hợp nhất nhé!",
                "Open the **Routine builder** or **Products** catalog to check Full INCI and browse verified products!",
            ),
            llm_used=bool(polished_prod),
        )

    # Paid model calls (query embedding, rerank, wording) are capped per day; past the cap the
    # assistant still answers, from the documents without model wording. Budget is claimed lazily
    # only when an actual OpenRouter call is about to run, so offline refusals/prompts spend zero.
    budget_checked = False
    budget_granted = False

    def llm_ok() -> bool:
        nonlocal budget_checked, budget_granted
        if not settings.openrouter_api_key:
            return False
        if not budget_checked:
            budget_checked = True
            budget_granted = _llm_budget.take(settings.ai_chat_llm_per_day)
        return budget_granted

    def _use_dense() -> bool:
        return bool(settings.openrouter_api_key and settings.ai_embedding_model) and llm_ok()

    resolved_query_holder = [rag_query]
    profile_ctx = format_profile_context(eff_profile_global, lang)

    def polish(grounded: str, allowed: set[str] | None = None) -> str | None:
        if not llm_ok():
            return None
        return _polish_with_openrouter(
            request.message,
            grounded,
            lang,
            client=http_client,
            allowed_citations=allowed,
            history=request.history,
            resolved_query=resolved_query_holder[0],
            profile_context=profile_ctx or None,
        )

    def _with_profile_note(resp: AiChatResponse) -> AiChatResponse:
        if not resp.llm_used and eff_profile_global is not None and not resp.refusal and not resp.hard_stop:
            note = _profile_offline_tailor_note(eff_profile_global, mentioned_now, lang)
            if note:
                resp.reply = f"{resp.reply}{note}"
        return resp

    # 3. Pairwise Active Interaction Q&A (grounded 100% on 55x55 + 407-pair table)
    if intent == "interaction_qa" and len(mentioned_now) >= 2:
        facts = lookup_interactions(mentioned_now, kb, lang=lang)
        fact_lines = [
            f"[PAIR-55x55] {f['active_a']} + {f['active_b']} → [{f['level']}]\n"
            f"  - Cơ chế: {f['mechanism']}\n"
            f"  - Cách dùng chuẩn: {f['guide']}"
            for f in facts
        ]
        grounded_text = "\n\n".join(fact_lines)
        polished = polish(grounded_text, {"PAIR-55x55", "MATRIX-55x55"})
        shown = [_public_fact(f) for f in facts]
        citations = _build_pair_citations(shown)
        # Without model wording, a one-line verdict per pair; the cards below carry the why and how,
        # so the reply does not repeat them (or show the table's internal codes).
        verdicts = "\n".join(f"- **{f['active_a']} + {f['active_b']}**: {_relation_words(f['relation'])}." for f in shown)
        return _with_profile_note(
            AiChatResponse(
                intent="interaction_qa",
                reply=polished or T(
                    f"Kết quả tra bảng tương tác hoạt chất:\n\n{verdicts}\n\nCơ chế và cách dùng đúng nằm ở thẻ bên dưới.",
                    f"From the active interaction table:\n\n{verdicts}\n\nThe cards below explain why and how to use them.",
                ),
                interactions=[InteractionFactOut(**f) for f in shown],
                citations=citations,
                llm_used=bool(polished),
            )
        )

    # 3B. Side-by-side active comparison Q&A (Rewrite -> Metadata Filter -> Hybrid Search -> Rerank -> Grounded)
    if intent == "compare_qa" and len(mentioned_now) >= 2:
        rewritten = _rewrite_query_for_rag(
            request.message,
            rag_query,
            request.history,
            llm_ok=llm_ok,
            profile_context=profile_ctx or None,
            client=http_client,
        )
        resolved_query_holder[0] = rewritten
        doc_types = infer_doc_types(rewritten, intent, mentioned_now)
        search_res = rag.search(rewritten, top_k=6, doc_types=doc_types, use_dense=_use_dense(), client=http_client)
        hits = search_res["hits"] if search_res["sufficient_evidence"] else []
        return _with_profile_note(_compare_answer(mentioned_now, kb, polish, lang, hits))

    # 4 & 5. Single-active & Knowledge Q&A: Rewrite -> Metadata Filter (doc_type) -> Hybrid Search -> Rerank -> Grounded + Citations
    if intent in ("active_qa", "knowledge_qa"):
        folded_msg_q = fold_vietnamese(request.message)
        is_scalp_only = bool(
            (
                re.search(r"\b(?:da\s+đầu|gàu|nấm\s+da\s+đầu|rụng\s+tóc|dầu\s+gội)\b", request.message.lower())
                or re.search(r"\b(?:dau\s+goi|tri\s+gau|nam\s+da\s+dau|rung\s+toc|toc\s+bet|shampoo|dandruff|scalp)\b", folded_msg_q)
            )
            and not re.search(r"\b(?:da\s+mat|kcn|kem\s+chong\s+nang|serum|retinol|bha|aha)\b", folded_msg_q)
        )
        if is_scalp_only:
            return AiChatResponse(
                intent="knowledge_qa",
                refusal=True,
                reply=T(
                    "Kho kiến thức của mình hiện chỉ tập trung vào **chăm sóc da mặt** và chưa có tài liệu đối chiếu về **da đầu / trị gàu / tóc**. "
                    "Với tình trạng gàu hoặc nấm da đầu, bạn nên tham khảo bác sĩ da liễu để được chọn hoạt chất gội phù hợp nhé!",
                    "My knowledge base focuses on **facial skincare** and does not cover **scalp, dandruff, or hair care**. "
                    "Please consult a dermatologist for scalp dandruff or fungal scalp treatment.",
                ),
            )
        folded_msg_qa = fold_vietnamese(request.message)
        is_weather_forecast = bool(
            re.search(
                r"\b(?:du bao thoi tiet|thoi tiet\b.*\b(?:mua|nhiet do|ngay mai|hom nay)|(?:ngay mai|hom nay)\s+co\s+mua|weather\b.*\b(?:today|tomorrow|forecast|rain|in\s+[a-z]+))\b",
                folded_msg_qa,
            )
            and not re.search(
                r"\b(?:da|skincare|skin|kem|serum|chong nang|kcn|duong am|mun|retinol|bha|aha|routine|sunscreen|moisturizer)\b",
                folded_msg_qa,
            )
        )
        if is_weather_forecast:
            return AiChatResponse(
                intent="knowledge_qa",
                refusal=True,
                reply=T(
                    "Xin lỗi bạn, câu hỏi dự báo thời tiết này nằm ngoài phạm vi **kho kiến thức chăm sóc da chuẩn khoa học** của hệ thống. "
                    "Nếu bạn muốn hỏi cách **chăm sóc da theo thời tiết nóng ẩm / hanh khô / ngồi điều hòa**, cứ nhắn mình nhé!",
                    "I don't have live weather forecast data — my knowledge base covers **evidence-based facial skincare**. "
                    "Feel free to ask how to adjust skincare for humid, cold/dry, or AC-office climates!",
                ),
            )
        rewritten = _rewrite_query_for_rag(
            request.message,
            rag_query,
            request.history,
            llm_ok=llm_ok,
            profile_context=profile_ctx or None,
            client=http_client,
        )
        resolved_query_holder[0] = rewritten
        doc_types = infer_doc_types(rewritten, intent, mentioned_now)
        rerank_prov = resolve_rerank_provider()
        cand_k = 12 if rerank_prov in CROSS_ENCODER_PROVIDERS else 8
        search_res = rag.search(rewritten, top_k=cand_k, doc_types=doc_types, use_dense=_use_dense(), client=http_client)
        hits = search_res["hits"] if search_res["sufficient_evidence"] else []
        oral = asks_about_ingestion(request.message)
        crag_used = False
        pre_reranked = False
        rerank_rejected = False

        # Corrective RAG (CRAG) Pass 2A: low-recall colloquial skincare phrasing recovery
        # Guarded by soft skincare hint so clearly off-topic queries (e.g. gold prices, weather) spend 0 LLM budget.
        if not hits and not oral and not mentioned_now and len(request.message.split()) >= 3 and _has_soft_skincare_hint(request.message):
            crag_q = _crag_reformulate_query(request.message, llm_ok=llm_ok, client=http_client)
            if crag_q and crag_q.lower() != rewritten.lower():
                search_res2 = rag.search(crag_q, top_k=cand_k, doc_types=None, use_dense=_use_dense(), client=http_client)
                if search_res2["sufficient_evidence"] and search_res2["hits"]:
                    search_res = search_res2
                    hits = search_res2["hits"]
                    rewritten = crag_q
                    resolved_query_holder[0] = crag_q
                    crag_used = True

        if oral:
            # Only a passage about diet that names the food or drink asked about: a general note on
            # sugar and milk is no answer to 'Uống nước chanh có đẹp da không'.
            food = _food_terms(request.message)
            hits = [
                h for h in hits
                if is_diet_passage(f"{h.get('section', '')}\n{h.get('body', h['content'])}")
                and (not food or any(f in fold_vietnamese(h.get("body", h["content"])) for f in food))
            ]

        # A follow-up that names no active of its own ('Dùng buổi sáng được không?' after 'Retinol là
        # gì?') is about the active carried from the earlier turn: passages that mention it go first.
        carried = [a for a in mentioned_now if a not in mentioned_raw]
        if hits and carried and not mentioned_raw:
            hits = _prefer_hits_mentioning(hits, carried)

        # Reranker Confidence Gate + CRAG Pass 2B (unfiltered full-corpus rescue or anti-hallucination reject).
        # Bypass cross-encoder on unaccented Vietnamese / teencode queries where accent-folded Hybrid RRF
        # outperforms multilingual cross-encoders and avoids false demotions/refusals.
        # Also protect clean accented Vietnamese queries that already have a strong RRF/question match
        # from being rejected to empty citations by cross-lingual scoring drops.
        skip_ce = is_unaccented_or_teencode_vi(request.message)
        if hits and not oral and not skip_ce and rerank_prov in CROSS_ENCODER_PROVIDERS and len(hits) > 1:
            rr_hits, used_prov = cross_encoder_rerank(rewritten, hits, top_n=3, client=http_client)
            if used_prov is not None:
                if passes_rerank_confidence(rr_hits):
                    hits = rr_hits
                    pre_reranked = True
                else:
                    # Low reranker confidence: try unfiltered full-corpus rescue once before rejecting
                    rescued = False
                    if search_res.get("filter_applied"):
                        full_res = rag.search(rewritten, top_k=cand_k, doc_types=None, use_dense=_use_dense(), client=http_client)
                        if full_res["sufficient_evidence"] and len(full_res["hits"]) > 1:
                            rr_full, used_full = cross_encoder_rerank(rewritten, full_res["hits"], top_n=3, client=http_client)
                            if used_full is not None and passes_rerank_confidence(rr_full):
                                hits = rr_full
                                pre_reranked = True
                                crag_used = True
                                rescued = True
                    if not rescued:
                        hits = []
                        rerank_rejected = True

        # Documents lead only when the message says more than the active's name.
        docs_lead = (
            bool(hits)
            and not hits[0]["base_doc_id"].startswith("ACT-")
            and (not mentioned_now or _says_more_than_actives(request.message) or offer_accepted is not None)
        )

        # An active named on its own ('Niacinamide là gì?', typed with or without accents) gets its
        # profile card, unless a document answers the question better ('kem chống nắng bị vón cục'
        # -> pilling playbook).
        names_only = bool(mentioned_raw) and not _says_more_than_actives(request.message)
        if (
            mentioned_now
            and (intent == "active_qa" or not hits or names_only)
            and not docs_lead
            and not oral
        ):
            return _with_profile_note(_active_answer(mentioned_now, kb, polish, extra_hits=hits, lang=lang))

        if hits:
            return _with_profile_note(
                _knowledge_answer(
                    rewritten,
                    hits,
                    polish,
                    llm_ok,
                    http_client,
                    lang,
                    pre_reranked=pre_reranked,
                    tools_used=["crag_recovery", "pubmed_rag"] if crag_used else [],
                )
            )

        if oral:
            return AiChatResponse(
                intent="knowledge_qa",
                refusal=True,
                reply=T(
                    "Kho kiến thức của mình chỉ nói về **sản phẩm bôi lên da**, chưa có tài liệu đối chiếu về việc ăn uống hay viên uống bổ sung này. "
                    "Bạn nên hỏi bác sĩ hoặc chuyên gia dinh dưỡng nhé. Nếu bạn muốn biết về hoạt chất đó **trong mỹ phẩm bôi**, cứ hỏi mình!",
                    "My knowledge base covers **products applied to the skin**; it has no verified source on eating, drinking or taking this as a supplement. "
                    "Please ask a doctor or a dietitian. If you meant the ingredient **in skincare**, just ask!",
                ),
            )

        # A skincare question the documents don't cover: answer from general knowledge, marked as
        # unsourced, rather than refuse. Off-topic questions come back None and are still refused.
        general = (
            _general_skincare_answer(request.message, lang=lang, llm_ok=llm_ok, client=http_client)
            if _has_soft_skincare_hint(request.message)
            else None
        )
        if general:
            return AiChatResponse(intent="knowledge_qa", reply=general, llm_used=True, tools_used=["general_knowledge"])

        # A question that names a skin type or goal, with nothing in the documents about it,
        # is better served by a routine frame than by a refusal (unless reranker explicitly rejected low-confidence chunks).
        if rerank_rejected or not any(k in signals_now for k in ("skin_type", "goals")):
            return AiChatResponse(
                intent="knowledge_qa",
                refusal=True,
                reply=T(
                    "Xin lỗi bạn, câu hỏi này nằm ngoài phạm vi **kho kiến thức chăm sóc da chuẩn khoa học** của hệ thống (hoặc chưa có tài liệu đối chiếu đủ tin cậy).\n\n"
                    "Bạn có thể hỏi mình về: *cơ chế & tương khắc 55 hoạt chất, phân biệt đẩy mụn/kích ứng, các loại mụn/thâm PIE-PIH, giải mã thành phần INCI, hoặc tìm kiếm & review "
                    f"{catalog_count} sản phẩm* nhé!",
                    "I don't have enough verified information in my skincare knowledge base to answer that reliably. "
                    f"Feel free to ask about skincare actives, ingredient interactions, purging vs. irritation, INCI flags, or searching/auditing our {catalog_count}-SKU product catalog!",
                ),
            )

    # 6. Routine Advisory (when AI auto routine-frame builder is off, hand off cleanly to Routine Builder & step-by-step product search)
    if not routine_on:
        return AiChatResponse(
            intent="routine_advisory",
            builder_handoff_url="/builder",
            inline_prompt=_paused_routine_next_steps(request, combined_text),
            reply=T(
                "Bạn có thể mở **Routine builder** bên dưới để tự ghép sản phẩm và chấm điểm tương khắc Full INCI theo hồ sơ da của mình!\n\n"
                "Hoặc nhắn ngay tại đây để mình hỗ trợ:\n"
                f"- **Tìm/gợi ý từng sản phẩm từ kho {catalog_count} SKU** *(VD: \"Gợi ý sữa rửa mặt cho da dầu dưới 300k\")*\n"
                "- **So sánh 2 chai**, **tìm bản dupe**, **check tương khắc hoạt chất**, **khám routine hiện tại**, hay hỏi **thứ tự thoa chuẩn** nhé!",
                "Open the **Routine builder** below to assemble your products and check Full INCI conflicts against your skin profile!\n\n"
                f"Or ask me right here to **search/compare our {catalog_count}-SKU catalog**, **find dupes**, **audit your current routine**, **check active conflicts**, or answer **skincare & layering questions**!",
            ),
        )

    # 6B. Full Routine Advisory (CP-SAT + 22-Invariant Auditor + /frames)
    base = _repo_profile_to_solver_defaults(request.profile)
    signals_all = extract_profile_signals(combined_text)

    skin_type = signals_all.get("skin_type") or base.get("skin_type")
    goals = signals_all.get("goals") or base.get("goals") or []

    if not skin_type and not goals:
        return AiChatResponse(
            intent="routine_advisory",
            reply=T(
                "Để mình lên khung routine chuẩn nhất cho bạn, cho mình biết nhanh loại da của bạn trước nhé:",
                "To build the best routine frame for you, tell me your skin type first:",
            ),
            inline_prompt=InlinePrompt(
                question=T("Loại da của bạn là gì?", "What is your skin type?"),
                field="skin_type",
                options=[
                    InlineChoice(label=T("Da dầu", "Oily"), value="Da mình là da dầu, muốn tư vấn routine"),
                    InlineChoice(label=T("Hỗn hợp thiên dầu", "Combo oily"), value="Da mình hỗn hợp thiên dầu, muốn tư vấn routine"),
                    InlineChoice(label=T("Hỗn hợp thiên khô", "Combo dry"), value="Da mình hỗn hợp thiên khô, muốn tư vấn routine"),
                    InlineChoice(label=T("Da khô", "Dry"), value="Da mình là da khô, muốn tư vấn routine"),
                ],
            ),
        )

    if not goals:
        return AiChatResponse(
            intent="routine_advisory",
            reply=T(
                "Mình đã ghi nhận loại da của bạn rồi! Bạn đang muốn ưu tiên cải thiện vấn đề nào nhất?",
                "Got your skin type! Which skin concern would you like to focus on first?",
            ),
            inline_prompt=InlinePrompt(
                question=T("Mục tiêu ưu tiên số 1?", "Top skincare goal?"),
                field="goal",
                options=[
                    InlineChoice(label=T("Mụn ẩn / đầu đen", "Clogged pores / acne"), value="Mình muốn trị mụn ẩn và đầu đen"),
                    InlineChoice(label=T("Mụn viêm đỏ", "Inflammatory acne"), value="Mình bị mụn viêm sưng đỏ mức nhẹ đến vừa"),
                    InlineChoice(label=T("Mờ thâm mụn (PIH/PIE)", "Fade acne marks"), value="Mình muốn mờ thâm mụn"),
                    InlineChoice(label=T("Phục hồi da yếu / khô", "Barrier repair"), value="Da mình đang yếu rát, muốn phục hồi hàng rào da"),
                    InlineChoice(label=T("Thu gọn LCL / Căng bóng", "Pores / Glass skin"), value="Mình muốn thu nhỏ lỗ chân lông và mịn da"),
                    InlineChoice(label=T("Chống lão hóa sớm", "Early anti-aging"), value="Mình muốn chống lão hóa sớm"),
                ],
            ),
        )

    eff_skin = skin_type or "combo_oily"
    # Said in the chat > saved skin profile > the page's setting.
    eff_weather = signals_all.get("weather") or base.get("weather") or request.weather
    eff_sens = signals_all.get("sensitivity") or base.get("sensitivity") or "med"
    eff_exp = signals_all.get("experience") or base.get("experience") or "new"
    eff_level = signals_all.get("level") or request.level
    eff_budget = signals_all.get("budget_vnd") or base.get("budget_vnd")

    owned_from_text, negated_from_text = detect_owned_and_negated_actives(combined_text)
    existing = [a for a in dict.fromkeys([*request.existing_actives, *owned_from_text]) if a not in negated_from_text]

    allergies = list(dict.fromkeys([*base.get("allergies", []), *signals_all.get("allergies", [])]))
    if 7 in negated_from_text or 13 in negated_from_text:
        if "salicylate" not in allergies:
            allergies.append("salicylate")

    prof = SolverProfile(
        active_goal=goals[0],
        queued_goals=goals[1:3],
        skin_type=eff_skin,
        weather=eff_weather,
        sensitivity=eff_sens,
        experience=eff_exp,
        level=eff_level,
        budget_vnd=eff_budget,
        existing_actives=existing,
        tolerated_existing_actives=request.tolerated_existing_actives,
        allergies=allergies,
        avoid_active_ids=sorted({*base.get("avoid_active_ids", []), *banned_ids(active_ids=negated_from_text)}),
        has_barrier_damage=request.has_barrier_damage or bool(signals_all.get("has_barrier_damage")),
        has_fungal_acne=request.has_fungal_acne or bool(signals_all.get("has_fungal_acne")),
        has_eye_concern=bool(signals_all.get("has_eye_concern")),
        has_dry_lips=bool(signals_all.get("has_dry_lips")),
        uses_makeup_or_waterproof_uv=bool(base.get("uses_makeup")),
    )
    solved = solve_routine(prof, kb)
    if solved["gate_action"] != "PROCEED":
        return AiChatResponse(intent="medical_stop", reply=solved["reason"], hard_stop=True)

    frame = to_routine_frame(prof, solved, kb, base_profile=request.profile)
    # Keep chat-detected avoid actives and allergies on the frame so Routine Builder enforces them too.
    extra_avoid = [
        SOLVER_ID_TO_ACTIVE_CLASS[aid]
        for aid in prof.avoid_active_ids
        if aid in SOLVER_ID_TO_ACTIVE_CLASS
    ]
    merged_avoid = list(dict.fromkeys([*frame.profile.avoid_actives, *extra_avoid]))
    merged_allergens = list(frame.profile.allergens)
    if "essential_oil" in allergies and AllergenGroup.essential_oil not in merged_allergens:
        merged_allergens.append(AllergenGroup.essential_oil)
    frame.profile = Profile.model_validate(
        {
            **frame.profile.model_dump(),
            "avoid_fragrance": frame.profile.avoid_fragrance or ("fragrance" in allergies),
            "allergens": merged_allergens,
            "avoid_actives": merged_avoid,
        }
    )
    frame_id = repository.create_frame(session, frame)
    frame_link = FrameLinkOut(id=frame_id, builder_path=f"/builder?frame={frame_id}")

    am_labels = ", ".join(s["label"] for s in solved["sessions"]["AM"])
    pm1_labels = ", ".join(s["label"] for s in solved["sessions"]["PM1"])
    rec_txt = ", ".join(n.replace("PM", "Tối ") for n in solved["rec_nights"])
    budget_txt = f" • Ngân sách tham khảo: {eff_budget:,}đ".replace(",", ".") if eff_budget else ""
    grounded_summary = (
        f"[CP-SAT-SOLVER] Mục tiêu ưu tiên: {solved['eff_goal_name']} (Vòng an toàn tối đa: Ring {solved['max_ring']}, "
        f"Sandwich: {'Bật' if solved['sandwich_mode'] else 'Tắt'}, "
        f"FA-Safe: {'Bắt buộc' if solved['fa_lock'] else 'Thường'}{budget_txt}).\n"
        f"Sáng: {am_labels}.\n"
        f"Tối 1: {pm1_labels}. Các đêm nghỉ phục hồi thuần: {rec_txt}.\n"
        f"Đã kiểm toán 22/22 luật an toàn & tạo khung routine mở thẳng trong Routine Builder."
    )
    polished = polish(grounded_summary, {"CP-SAT-SOLVER"})
    default_reply = (
        f"Mình đã tính toán xong khung routine tối ưu bằng bộ giải an toàn cho mục tiêu **{solved['eff_goal_name']}** "
        f"(đã kiểm tra 22/22 luật tương khắc hoạt chất & chia lịch Skin Cycling — nghỉ phục hồi vào **{rec_txt}**).\n\n"
        f"Bạn xem chi tiết lịch Sáng & 4 tối bên dưới, sau đó bấm **Mở khung này trong Routine builder** để chọn sản phẩm thật theo đúng ngân sách nhé!"
        if lang == "vi"
        else f"I generated an optimized, safety-verified routine frame for **{solved['eff_goal_name']}** "
        f"(all 22 safety & conflict invariants passed, with recovery nights on **{rec_txt}**).\n\n"
        f"Review the Morning & 4-night Skin Cycling card below, then click **Open frame in Routine builder** to pick real products!"
    )
    return AiChatResponse(
        intent="routine_advisory",
        reply=polished or default_reply,
        routine_card=_to_routine_card(
            solved,
            db_session=session,
            profile=request.profile,
            solver_skin_type=eff_skin,
            solver_sensitivity=eff_sens,
            budget_vnd=eff_budget,
            has_barrier_damage=prof.has_barrier_damage,
            has_fungal_acne=prof.has_fungal_acne,
            lang=lang,
        ),
        frame=frame_link,
        llm_used=bool(polished),
    )
