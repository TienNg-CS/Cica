"""AI Skincare Assistant orchestration service (7-Layer Hybrid RAG + OR-Tools CP-SAT + OpenRouter LLM).

Architecture guarantees:
- Layer 1 Hard Guardrail scans BOTH current message AND conversation history.
- Layer 2 Router dispatches cleanly to: medical_stop | product_handoff | interaction_qa |
  active_qa | knowledge_qa (Hybrid RAG + Citations + Refusal) | routine_advisory (CP-SAT).
- All routine outputs are generated deterministically by CP-SAT + 22-Invariant Auditor.
- All knowledge Q&A answers cite retrieved [doc_id] chunks and refuse cleanly on out-of-corpus queries.
"""

from __future__ import annotations

import logging
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import repository
from ..config import settings
from ..i18n import Lang, T
from ..models import Concern, Experience, Profile, Sensitivity, SkinType
from .knowledge import (
    COMPARE_CUES,
    INTERACTION_CUES,
    classify_intent,
    detect_actives,
    detect_medical_stop,
    detect_owned_and_negated_actives,
    extract_profile_signals,
    lookup_active_info,
    lookup_interactions,
    lookup_top_active_relations,
)
from ..scoring.kb import fold_vietnamese
from .rag_store import HybridRagStore, get_rag_store
from .solver import KnowledgeBase, SolverProfile, load_kb, solve_routine, to_routine_frame

log = logging.getLogger(__name__)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# ---------------------------------------------------------------------------
# API Request / Response Schemas
# ---------------------------------------------------------------------------


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str


class InlineChoice(BaseModel):
    label: str
    value: str


class InlinePrompt(BaseModel):
    question: str
    field: str
    options: list[InlineChoice]


class RoutineStepOut(BaseModel):
    stage: float
    lt: str
    active_id: int | None = None
    label: str
    notes: list[str] = Field(default_factory=list)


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


class FrameLinkOut(BaseModel):
    id: str
    builder_path: str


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


class AiChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)
    profile: Profile | None = None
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
    inline_prompt: InlinePrompt | None = None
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
    pregnant_or_nursing: bool = False
    acne_severity: int = Field(default=0, ge=0, le=3)
    skin_disease_or_allergy: bool = False
    has_barrier_damage: bool = False
    has_fungal_acne: bool = False
    wants_skip_sunscreen: bool = False
    uses_makeup_or_waterproof_uv: bool = False
    has_eye_concern: bool = False
    has_dry_lips: bool = False
    save_frame: bool = True


class AiSolveResponse(BaseModel):
    gate_action: str
    reason: str | None = None
    routine_card: RoutineCardOut | None = None
    frame: FrameLinkOut | None = None


class AiMetaResponse(BaseModel):
    ai_llm_enabled: bool
    ai_embedding_enabled: bool
    kb_chunks_count: int
    goals: list[dict[str, Any]]
    popular_existing_actives: list[dict[str, Any]]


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
        "skin_type": skin_map[p.skin_type],
        "sensitivity": sens_map[p.sensitivity],
        "experience": exp_map[p.experience],
        "budget_vnd": p.budget_vnd,
        "goals": goals,
        "allergies": allergies,
    }


def _openrouter_chat(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 550,
    client: httpx.Client | None = None,
) -> str | None:
    if not settings.openrouter_api_key:
        return None
    body = {
        "model": settings.ai_chat_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.15,
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": settings.frontend_url,
        "X-Title": "SkinRoutine AI",
    }
    http = client or httpx.Client(timeout=20.0)
    try:
        resp = http.post(OPENROUTER_URL, json=body, headers=headers, timeout=20.0)
        if resp.status_code != 200:
            return None
        data = resp.json()
        content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content")
        return content.strip() if isinstance(content, str) and content.strip() else None
    except Exception as exc:
        log.warning("OpenRouter chat call skipped: %s", exc)
        return None
    finally:
        if client is None:
            http.close()


def _polish_with_openrouter(
    user_message: str, grounded_facts: str, lang: Lang, client: httpx.Client | None = None
) -> str | None:
    sys_prompt = (
        "Bạn là trợ lý hỏi đáp skincare chuyên nghiệp, thân thiện, rõ ràng, có cấu trúc gạch đầu dòng gọn gàng (tối đa 240 chữ). "
        "QUY TẮC CỨNG:\n"
        "- Chỉ dùng ĐÚNG dữ kiện từ phần DỮ LIỆU ĐÃ KIỂM CHỨNG bên dưới; trích dẫn mã [DOC-...] / [ACT-...] / [PAIR-55x55] khi có.\n"
        "- Tuyệt đối KHÔNG tự bịa thêm hoạt chất, KHÔNG gợi ý tên thương hiệu mỹ phẩm ngoài đời.\n"
        "- KHÔNG kê thuốc kê đơn (Tretinoin, Adapalene, Tazarotene, Hydroquinone, Kháng sinh).\n"
        "- Nếu dữ liệu không đủ để trả lời câu hỏi, hãy nói rõ là không đủ thông tin trong kho dữ liệu."
        if lang == "vi"
        else "You are a concise, friendly skincare assistant using clean bullet points (max 220 words). STRICT RULES:\n"
        "- Use ONLY the VERIFIED DOCUMENTS below and cite [doc_id] when present.\n"
        "- NEVER invent actives, brand names, or prescription drugs.\n"
        "- If insufficient information is present, refuse politely rather than guessing."
    )
    return _openrouter_chat(
        sys_prompt,
        f"Question:\n{user_message}\n\nVERIFIED DOCUMENTS / FACTS:\n{grounded_facts}",
        max_tokens=650,
        client=client,
    )


FOLLOWUP_CUES = (
    "vay ", "the ", "con ", "chat nay", "cai do", "cai nay", "no ", "dung chung voi",
    "ket hop voi", "mix voi", "so voi", "bao lau", "nong do", "cach dung", "may lan",
    "co bi", "dung buoi", "sang hay toi", "what about", "how about", "can i mix",
)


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
    is_followup = len(folded.split()) <= 14 and any(cue in folded for cue in FOLLOWUP_CUES)
    wants_pair_from_prev = (
        len(mentioned_now) == 1
        and (any(c in folded for c in INTERACTION_CUES) or any(c in folded for c in COMPARE_CUES))
    )
    if not (is_followup or wants_pair_from_prev):
        return mentioned_now, message

    prior_user_msgs = [t.text for t in reversed(history) if t.role == "user"][:2]
    prior_actives: list[int] = []
    for ptxt in prior_user_msgs:
        for aid in detect_actives(ptxt):
            if aid not in prior_actives:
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

    if prior_actives and not mentioned_now:
        ctx_names = " ".join(kb.names[a] for a in prior_actives[:2])
        rag_query = f"{ctx_names} {message}".strip()
    elif not mentioned_now and prior_user_msgs:
        rag_query = f"{prior_user_msgs[0]} {message}".strip()
    else:
        rag_query = message
    return eff_actives, rag_query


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


def _to_routine_card(solved: dict[str, Any]) -> RoutineCardOut:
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
        sessions={k: [RoutineStepOut(**s) for s in v] for k, v in solved["sessions"].items()},
        synergies=[SynergyOut(**s) for s in solved["synergies"]],
        kept_existing=solved["kept_existing"],
        dropped_existing=[DroppedItemOut(**d) for d in solved["dropped_existing"]],
    )


# ---------------------------------------------------------------------------
# Public Service Entry Points
# ---------------------------------------------------------------------------


def ai_meta(kb: KnowledgeBase | None = None, rag: HybridRagStore | None = None) -> AiMetaResponse:
    kb = kb or load_kb()
    rag = rag or get_rag_store()
    popular_ids = [1, 2, 7, 8, 9, 10, 14, 15, 16, 25, 27, 28, 34, 39, 40]
    return AiMetaResponse(
        ai_llm_enabled=bool(settings.openrouter_api_key),
        ai_embedding_enabled=bool(settings.openrouter_api_key and settings.ai_embedding_model),
        kb_chunks_count=len(rag.chunks),
        goals=[{"idx": i, "label": kb.prob_names[i]} for i in range(15)],
        popular_existing_actives=[{"id": aid, "label": kb.names[aid]} for aid in popular_ids],
    )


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
        frame = to_routine_frame(prof, solved, kb)
        fid = repository.create_frame(session, frame)
        frame_out = FrameLinkOut(id=fid, builder_path=f"/builder?frame={fid}")

    return AiSolveResponse(
        gate_action="PROCEED",
        routine_card=_to_routine_card(solved),
        frame=frame_out,
    )


def handle_chat(
    request: AiChatRequest,
    session: Session,
    *,
    lang: Lang = "vi",
    kb: KnowledgeBase | None = None,
    rag: HybridRagStore | None = None,
    http_client: httpx.Client | None = None,
) -> AiChatResponse:
    kb = kb or load_kb()
    rag = rag or get_rag_store()

    user_history_text = " ".join(t.text for t in request.history if t.role == "user")
    combined_text = f"{user_history_text} {request.message}".strip()

    # 1. Layer 1 Hard Safety Guardrail across BOTH current message AND conversation history!
    stop_code, stop_msg = detect_medical_stop(combined_text)
    if stop_code:
        return AiChatResponse(
            intent="medical_stop",
            reply=stop_msg
            if lang == "vi"
            else "This situation (pregnancy/breastfeeding, severe cystic acne, or an active dermatological condition) "
            "is outside cosmetic skincare advice. Please consult a dermatologist directly.",
            hard_stop=True,
        )

    mentioned_raw = detect_actives(request.message)
    mentioned_now, rag_query = _resolve_followup_context(request.message, request.history, mentioned_raw, kb)
    signals_now = extract_profile_signals(request.message)
    intent = classify_intent(request.message, mentioned_now, signals_now)

    # Multi-turn continuity: if user just replied to an inline_prompt with only skin_type/goal, keep in routine_advisory
    if request.history and any(k in signals_now for k in ("skin_type", "goals")) and intent not in ("interaction_qa", "compare_qa", "product_handoff"):
        last_asst = next((t.text for t in reversed(request.history) if t.role == "assistant"), "")
        if "loại da" in last_asst.lower() or "mục tiêu" in last_asst.lower() or "skin type" in last_asst.lower():
            intent = "routine_advisory"

    # 2. Branded Product / Audit Handoff -> Routine Builder
    if intent == "product_handoff":
        return AiChatResponse(
            intent="product_handoff",
            builder_handoff_url="/builder",
            reply=T(
                "Trợ lý AI chỉ tư vấn ở tầng **hoạt chất và khung routine chuẩn khoa học**, không tự chấm điểm hay đề xuất theo tên hãng mỹ phẩm cụ thể để tránh sai lệch thành phần.\n\n"
                "Để **check kích ứng Full INCI của từng chai sản phẩm**, lọc theo thương hiệu/ngân sách và chấm điểm routine thật từ kho sản phẩm, bạn mở thẳng **Routine builder** hoặc trang **Sản phẩm** nhé!",
                "The AI assistant focuses on **actives and routine frameworks** rather than reviewing specific branded products.\n\n"
                "To run a **full-INCI conflict & irritation check** on specific bottles or browse verified products by brand and budget, head directly to the **Routine builder**!",
            ),
        )

    # 3. Pairwise Active Interaction Q&A (grounded 100% on 55x55 + 407-pair table)
    if intent == "interaction_qa" and len(mentioned_now) >= 2:
        facts = lookup_interactions(mentioned_now, kb)
        fact_lines = [
            f"[PAIR-55x55] {f['active_a']} + {f['active_b']} → [{f['level']}]\n"
            f"  - Cơ chế: {f['mechanism']}\n"
            f"  - Cách dùng chuẩn: {f['guide']}"
            for f in facts
        ]
        grounded_text = "\n\n".join(fact_lines)
        polished = _polish_with_openrouter(request.message, grounded_text, lang, client=http_client)
        citations = [
            CitationOut(
                doc_id="MATRIX-55x55",
                title="Ma trận tương khắc & tương sinh 55 hoạt chất",
                section=f"{facts[0]['active_a']} × {facts[0]['active_b']}",
                doc_type="actives_and_layering",
                score=1.0,
            )
        ]
        return AiChatResponse(
            intent="interaction_qa",
            reply=polished or (
                f"Kết quả kiểm tra tương tác hoạt chất chuẩn khoa học:\n\n{grounded_text}"
                if lang == "vi"
                else f"Verified active interaction check:\n\n{grounded_text}"
            ),
            interactions=[InteractionFactOut(**f) for f in facts],
            citations=citations,
            llm_used=bool(polished),
        )

    # 3B. Active Comparison Q&A (compare 2-3 actives side-by-side + 55x55 note + Hybrid RAG context)
    if intent == "compare_qa" and len(mentioned_now) >= 2:
        infos = lookup_active_info(mentioned_now[:3], kb)
        facts = lookup_interactions(mentioned_now[:3], kb)
        cmp_lines = [
            f"[ACT-{inf['id']:02d}] **{inf['name']}** ({inf['group']})\n"
            f"  - Độ khỏe & Nồng độ: {inf['ring']}\n"
            f"  - Hợp nhất loại da: {', '.join(inf['best_skins']) if inf['best_skins'] else 'Tùy cơ địa'}\n"
            f"  - Mạnh nhất cho: {', '.join(inf['top_goals']) if inf['top_goals'] else 'Hỗ trợ chăm sóc da'}\n"
            f"  - Chỉ buổi tối: {'Có' if inf['pm_only'] else 'Không'} • FA-Safe: {inf['fa_safe']}\n"
            f"  - Ghi chú lâm sàng: {inf['note']}"
            for inf in infos
        ]
        inter_lines = [
            f"[PAIR-55x55] Phối hợp {f['active_a']} + {f['active_b']}: [{f['level']}] — {f['guide']}"
            for f in facts[:3]
        ]
        search_res = rag.search(rag_query, top_k=4, client=http_client)
        extra_hits = [h for h in search_res["hits"] if not h["base_doc_id"].startswith("ACT-")][:2]
        doc_lines = [f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in extra_hits]

        grounded_text = "\n\n".join(cmp_lines + inter_lines + doc_lines)
        polished = _polish_with_openrouter(request.message, grounded_text, lang, client=http_client)
        citations = [
            CitationOut(
                doc_id=f"ACT-{inf['id']:02d}",
                title=inf["name"],
                section="So sánh hoạt chất",
                doc_type="actives_and_layering",
                score=1.0,
            )
            for inf in infos
        ] + [
            CitationOut(
                doc_id=h["doc_id"],
                title=h["title"],
                section=h["section"],
                doc_type=h["doc_type"],
                score=h["rrf_score"],
            )
            for h in extra_hits
        ]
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

    # 4. Single Active Q&A (profile + top 55x55 relations + Hybrid RAG retrieval)
    if intent == "active_qa" and mentioned_now:
        infos = lookup_active_info(mentioned_now, kb)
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
                f"  - Chỉ buổi tối: {'Có' if inf['pm_only'] else 'Không'} • FA-Safe: {inf['fa_safe']}\n"
                f"  - Lưu ý: {inf['note']}{rel_txt}"
            )
        search_res = rag.search(rag_query, top_k=4, client=http_client)
        extra_hits = [h for h in search_res["hits"] if not h["base_doc_id"].startswith("ACT-")][:2]
        doc_lines = [f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in extra_hits]

        grounded_text = "\n\n".join(lines + doc_lines)
        polished = _polish_with_openrouter(request.message, grounded_text, lang, client=http_client)
        citations = [
            CitationOut(
                doc_id=f"ACT-{inf['id']:02d}",
                title=inf["name"],
                section="Hồ sơ hoạt chất",
                doc_type="actives_and_layering",
                score=1.0,
            )
            for inf in infos
        ] + [
            CitationOut(
                doc_id=h["doc_id"],
                title=h["title"],
                section=h["section"],
                doc_type=h["doc_type"],
                score=h["rrf_score"],
            )
            for h in extra_hits
        ]
        return AiChatResponse(
            intent="active_qa",
            reply=polished or "\n\n".join(lines),
            citations=citations,
            llm_used=bool(polished),
        )

    # 5. Hybrid RAG Knowledge / Troubleshooting / Lifestyle / Diagnosis Q&A
    if intent == "knowledge_qa":
        search_res = rag.search(rag_query, top_k=6, client=http_client)
        if not search_res["sufficient_evidence"]:
            return AiChatResponse(
                intent="knowledge_qa",
                refusal=True,
                reply=T(
                    "Xin lỗi bạn, câu hỏi này nằm ngoài phạm vi **kho kiến thức chăm sóc da chuẩn khoa học** của hệ thống (hoặc chưa có tài liệu đối chiếu đủ tin cậy).\n\n"
                    "Bạn có thể hỏi mình về: *cơ chế & tương khắc 55 hoạt chất, phân biệt đẩy mụn/kích ứng, các loại mụn/thâm PIE-PIH, giải mã thành phần INCI, hoặc lên khung routine + Skin Cycling* nhé!",
                    "I don't have enough verified information in my skincare knowledge base to answer that reliably. "
                    "Feel free to ask about skincare actives, ingredient interactions, purging vs. irritation, INCI flags, or building a routine frame!",
                ),
            )

        reranked = _llm_rerank_hits(request.message, search_res["hits"], top_n=3, client=http_client)
        doc_blocks = [f"[{h['doc_id']}] ({h['title']} — {h['section']})\n{h['content']}" for h in reranked]
        grounded_docs = "\n\n---\n\n".join(doc_blocks)
        polished = _polish_with_openrouter(request.message, grounded_docs, lang, client=http_client)

        citations = [
            CitationOut(
                doc_id=h["doc_id"],
                title=h["title"],
                section=h["section"],
                doc_type=h["doc_type"],
                score=h["rrf_score"],
            )
            for h in reranked
        ]
        # Clean deterministic grounded answer when LLM key is absent
        top = reranked[0]
        cite_tags = " ".join(f"[{h['doc_id']}]" for h in reranked[:2])
        offline_answer = f"**{top['title']}** *({top['section']})* {cite_tags}\n\n{top['content']}"
        return AiChatResponse(
            intent="knowledge_qa",
            reply=polished or offline_answer,
            citations=citations,
            llm_used=bool(polished),
        )

    # 6. Routine Advisory (CP-SAT + 22-Invariant Auditor + /frames)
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
    eff_weather = signals_all.get("weather") or request.weather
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
        has_barrier_damage=request.has_barrier_damage or bool(signals_all.get("has_barrier_damage")),
        has_fungal_acne=request.has_fungal_acne or bool(signals_all.get("has_fungal_acne")),
        has_eye_concern=bool(signals_all.get("has_eye_concern")),
        has_dry_lips=bool(signals_all.get("has_dry_lips")),
    )
    solved = solve_routine(prof, kb)
    if solved["gate_action"] != "PROCEED":
        return AiChatResponse(intent="medical_stop", reply=solved["reason"], hard_stop=True)

    frame = to_routine_frame(prof, solved, kb, base_profile=request.profile)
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
    polished = _polish_with_openrouter(request.message, grounded_summary, lang, client=http_client)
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
        routine_card=_to_routine_card(solved),
        frame=frame_link,
        llm_used=bool(polished),
    )
