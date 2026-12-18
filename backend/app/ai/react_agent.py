"""Native LLM Tool-Calling (ReAct Loop) Orchestrator for SkinRoutine AI.

Exposes OpenRouter/OpenAI-compatible `AGENT_TOOLS` so the LLM can autonomously plan,
invoke multiple verified domain tools across iterations (max 3), and synthesize a
single grounded answer backed by:
  1. `search_pubmed_rag`        — 165-chunk Hybrid RAG + Cross-Encoder Reranker
  2. `check_active_interaction` — 55x55 / 407-pair clinical interaction matrix
  3. `search_products`          — Live 978-SKU SQL catalog + Full INCI + Skin Quiz
  4. `find_ml_dupes`            — Position-weighted TF-IDF Cosine Similarity Dupe Finder
  5. `audit_saved_routine`      — Routine Doctor deterministic 0-100 scorer
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlalchemy.orm import Session

from ..config import settings
from ..i18n import Lang
from ..models import Profile, Routine, SkinType
from ..scoring import score as score_user_routine
from .. import repository, user_products
from .knowledge import detect_actives, infer_doc_types, lookup_interactions
from .products_tool import handle_product_query
from .rag_store import CROSS_ENCODER_PROVIDERS, HybridRagStore, cross_encoder_rerank, is_unaccented_or_teencode_vi, resolve_rerank_provider
from .active_kb import KnowledgeBase

log = logging.getLogger(__name__)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

AGENT_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_pubmed_rag",
            "description": (
                "Search the PubMed-backed skincare knowledge base (skin barrier, purging vs breakout, "
                "layering order, acne, pigmentation, sunscreens, actives). Always use for scientific explanations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Self-contained Vietnamese or English search query.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_active_interaction",
            "description": (
                "Check the clinical 55x55 / 407-pair interaction matrix to see if two or more skincare actives "
                "(e.g. Retinol, BHA, AHA, Vitamin C, Niacinamide, Benzoyl Peroxide) can be combined."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "active_names": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of active ingredient names mentioned by the user.",
                    }
                },
                "required": ["active_names"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": (
                "Search the live 978-SKU skincare product catalog by category, active ingredient, budget (VND), "
                "and user Skin Quiz profile (skin type, sensitivity, allergies)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Shopping query including product type, actives, and budget if any (e.g. 'kem dưỡng phục hồi dưới 350k').",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_ml_dupes",
            "description": (
                "Run Position-Weighted INCI TF-IDF Cosine Similarity ML Dupe Finder to find cheaper or gentler "
                "formula alternatives for a named reference product."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_query": {
                        "type": "string",
                        "description": "Reference product name/brand plus any price limit (e.g. 'dupe rẻ hơn của Paula Choice BHA 2% dưới 400k').",
                    }
                },
                "required": ["product_query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "audit_saved_routine",
            "description": "Run Routine Doctor on the user's saved AM/PM routine to get a 0-100 score, conflict issues, and fixes.",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
]


@dataclass
class AgentExecutionState:
    tools_used: list[str] = field(default_factory=list)
    rag_hits: list[dict[str, Any]] = field(default_factory=list)
    interactions: list[dict[str, Any]] = field(default_factory=list)
    products: list[dict[str, Any]] = field(default_factory=list)
    product_grounded_facts: str = ""
    allowed_citations: set[str] = field(default_factory=set)


@dataclass
class AgentRunResult:
    reply: str | None
    messages: list[dict[str, Any]]
    state: AgentExecutionState
    stream_ready: bool = False


def _execute_tool(
    name: str,
    args: dict[str, Any],
    *,
    state: AgentExecutionState,
    session: Session | None,
    kb: KnowledgeBase,
    rag: HybridRagStore,
    profile: Profile | None,
    routine: Routine | None,
    lang: Lang,
    http_client: httpx.Client | None,
    user_id: int | None = None,
    has_barrier_damage: bool = False,
    has_fungal_acne: bool = False,
) -> str:
    if name == "search_pubmed_rag":
        query = str(args.get("query") or "").strip()
        if not query:
            return json.dumps({"error": "empty query"})
        mentioned = detect_actives(query)
        doc_types = infer_doc_types(query, "knowledge_qa", mentioned)
        cand_k = 12 if resolve_rerank_provider() in CROSS_ENCODER_PROVIDERS else 8
        use_dense = bool(settings.openrouter_api_key and settings.ai_embedding_model)
        s_res = rag.search(query, top_k=cand_k, doc_types=doc_types, use_dense=use_dense, client=http_client)
        hits = [h for h in (s_res["hits"] if s_res["sufficient_evidence"] else []) if not h["base_doc_id"].startswith("ACT-")]
        if hits and resolve_rerank_provider() in CROSS_ENCODER_PROVIDERS and len(hits) > 1 and not is_unaccented_or_teencode_vi(query):
            hits, _ = cross_encoder_rerank(query, hits, top_n=3, client=http_client)
        else:
            hits = hits[:3]
        if not hits:
            return json.dumps({"found": 0, "message": "No matching PubMed KB sections found."})
        if "pubmed_rag" not in state.tools_used:
            state.tools_used.append("pubmed_rag")
        seen_ids = {h["doc_id"] for h in state.rag_hits}
        for h in hits:
            if h["doc_id"] not in seen_ids:
                seen_ids.add(h["doc_id"])
                state.rag_hits.append(h)
                state.allowed_citations.add(h["doc_id"])
        return json.dumps(
            {
                "found": len(hits),
                "passages": [
                    {
                        "doc_id": h["doc_id"],
                        "title": h["title"],
                        "section": h["section"],
                        "source_id": str(h.get("source_id") or ""),
                        "content": str(h.get("body") or h["content"])[:2200],
                        "safety": str(h.get("parent_safety") or "")[:900],
                    }
                    for h in hits
                ],
            },
            ensure_ascii=False,
        )

    if name == "check_active_interaction":
        raw_names = args.get("active_names") or []
        joined = " ".join(str(x) for x in raw_names)
        aids = detect_actives(joined)
        if len(aids) < 2:
            return json.dumps({"error": "Need at least 2 recognized skincare actives.", "detected": aids})
        facts = lookup_interactions(aids, kb, lang=lang)
        if not facts:
            return json.dumps({"found": 0})
        if "interaction_matrix" not in state.tools_used:
            state.tools_used.append("interaction_matrix")
        state.allowed_citations.update({"PAIR-55x55", "MATRIX-55x55"})
        existing_pairs = {(f["active_a"], f["active_b"]) for f in state.interactions}
        for f in facts:
            if (f["active_a"], f["active_b"]) not in existing_pairs:
                existing_pairs.add((f["active_a"], f["active_b"]))
                state.interactions.append(f)
        return json.dumps({"found": len(facts), "interactions": facts}, ensure_ascii=False)

    if name in ("search_products", "find_ml_dupes"):
        q = str(args.get("query") or args.get("product_query") or "").strip()
        if name == "find_ml_dupes" and "dupe" not in q.lower():
            q = f"dupe {q}"
        prod_res = handle_product_query(
            q,
            session,
            profile=profile,
            user_id=user_id,
            has_barrier_damage=has_barrier_damage,
            has_fungal_acne=has_fungal_acne,
            lang=lang,
            http_client=http_client,
        )
        cards = prod_res.get("products", [])
        if not cards:
            return json.dumps({"found": 0, "message": "No matching products found in catalog."})
        if prod_res.get("mode") == "ml_dupe_finder" and "ml_dupe_finder" not in state.tools_used:
            state.tools_used.append("ml_dupe_finder")
        if "product_catalog" not in state.tools_used:
            state.tools_used.append("product_catalog")
        seen_pids = {c["id"] for c in state.products}
        for c in cards:
            if c["id"] not in seen_pids:
                seen_pids.add(c["id"])
                state.products.append(c)
        facts_txt = str(prod_res.get("grounded_facts") or "")
        if facts_txt:
            state.product_grounded_facts = f"{state.product_grounded_facts}\n{facts_txt}".strip()
        return json.dumps(
            {
                "mode": prod_res.get("mode"),
                "found": len(cards),
                "grounded_facts": facts_txt,
            },
            ensure_ascii=False,
        )

    if name == "audit_saved_routine":
        if routine is None or (not routine.am and not routine.pm):
            return json.dumps({"found": False, "message": "User has no saved AM/PM routine yet."})
        all_ids = list(dict.fromkeys([*routine.am, *routine.pm]))
        catalog_map = {}
        if session is not None:
            catalog_map.update(repository.get_products(session, all_ids))
            if user_id is not None:
                catalog_map.update(user_products.get_for(session, user_id, all_ids))
        else:
            catalog_map = {p.id: p for p in repository.load_seed() if p.id in all_ids}
        clean_am = [pid for pid in routine.am if pid in catalog_map]
        clean_pm = [pid for pid in routine.pm if pid in catalog_map]
        if not clean_am and not clean_pm:
            return json.dumps({"found": False, "message": "Saved routine products not in catalog."})
        clean_r = Routine(am=clean_am, pm=clean_pm, pm_days={k: v for k, v in routine.pm_days.items() if k in clean_pm})
        res = score_user_routine(profile or Profile(skin_type=SkinType.combination), clean_r, catalog_map)
        if "routine_doctor" not in state.tools_used:
            state.tools_used.append("routine_doctor")
        return json.dumps(
            {
                "total": res.total,
                "grade": res.grade,
                "issues": [{"severity": i.severity, "message": i.message} for i in res.issues[:6]],
                "criteria": [{"label": c.label, "score": c.score} for c in res.criteria],
            },
            ensure_ascii=False,
        )

    return json.dumps({"error": f"Unknown tool: {name}"})


def run_react_agent(
    user_message: str,
    *,
    session: Session | None,
    kb: KnowledgeBase,
    rag: HybridRagStore,
    profile: Profile | None,
    routine: Routine | None,
    profile_context: str,
    history_turns: list[tuple[str, str]],
    lang: Lang,
    http_client: httpx.Client | None = None,
    max_iters: int = 3,
    on_tool_call: Callable[[str], None] | None = None,
    user_id: int | None = None,
    has_barrier_damage: bool = False,
    has_fungal_acne: bool = False,
) -> AgentRunResult | None:
    """Execute a native OpenRouter ReAct tool-calling loop. Returns None if API is unavailable or no tools used."""
    if not settings.openrouter_api_key:
        return None

    sys_prompt = (
        "Bạn là **Cica** — Trợ lý Da liễu AI (ReAct Multi-Tool Agent). "
        "Hãy gọi các công cụ được cung cấp (`check_active_interaction`, `search_pubmed_rag`, `search_products`, `find_ml_dupes`, `audit_saved_routine`) "
        "để thu thập ĐỦ dữ kiện trước khi trả lời.\n"
        "QUY TẮC CỨNG:\n"
        "- Chỉ dùng ĐÚNG dữ kiện, mã trích dẫn [KB-...]/[PAIR-55x55], tên sản phẩm và giá từ kết quả công cụ.\n"
        "- Tuyệt đối KHÔNG bịa thương hiệu, giá bán, hoặc kê thuốc kê đơn.\n"
        "- Trả lời ngắn gọn, mạch lạc (tối đa 240 chữ) bằng tiếng Việt."
        if lang == "vi"
        else "You are **Cica**, a ReAct Multi-Tool Skincare AI Agent. "
        "Call the provided tools to gather ALL verified facts before answering.\n"
        "STRICT RULES:\n"
        "- Use ONLY facts, [doc_id] citations, product names, and prices returned by tools.\n"
        "- NEVER invent brands, prices, citations, or prescribe Rx drugs.\n"
        "- Answer concisely (max 230 words) in English."
    )
    if profile_context:
        sys_prompt += f"\n\nUSER SKIN PROFILE (Skin Quiz): {profile_context}"

    messages: list[dict[str, Any]] = [{"role": "system", "content": sys_prompt}]
    for role, txt in history_turns[-4:]:
        messages.append({"role": role, "content": txt[:240]})
    messages.append({"role": "user", "content": user_message})

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "HTTP-Referer": settings.frontend_url,
        "X-Title": "SkinRoutine ReAct Agent",
    }
    state = AgentExecutionState()
    http = http_client or httpx.Client(timeout=25.0)
    try:
        for _ in range(max_iters):
            body = {
                "model": settings.ai_chat_model,
                "messages": messages,
                "tools": AGENT_TOOLS,
                "tool_choice": "auto",
                "max_tokens": 700 + 1536,  # headroom for hidden reasoning tokens
                "temperature": 0.15,
                "reasoning": {"effort": "low", "exclude": True},
            }
            resp = http.post(OPENROUTER_URL, json=body, headers=headers, timeout=25.0)
            if resp.status_code == 400:
                body.pop("reasoning", None)
                resp = http.post(OPENROUTER_URL, json=body, headers=headers, timeout=25.0)
            if resp.status_code != 200:
                log.warning("OpenRouter ReAct call returned HTTP %s", resp.status_code)
                return None
            data = resp.json()
            msg = ((data.get("choices") or [{}])[0]).get("message") or {}
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                content = msg.get("content")
                if not state.tools_used:
                    # Model answered without calling any tool -> let deterministic pipeline handle safely
                    return None
                return AgentRunResult(reply=content, messages=messages, state=state, stream_ready=False)

            messages.append(
                {
                    "role": "assistant",
                    "content": msg.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )
            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = str(fn.get("name") or "")
                raw_args = fn.get("arguments") or "{}"
                try:
                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except Exception:
                    parsed_args = {}
                if on_tool_call and fn_name:
                    on_tool_call(fn_name)
                tool_out = _execute_tool(
                    fn_name,
                    parsed_args,
                    state=state,
                    session=session,
                    kb=kb,
                    rag=rag,
                    profile=profile,
                    routine=routine,
                    lang=lang,
                    http_client=http,
                    user_id=user_id,
                    has_barrier_damage=has_barrier_damage,
                    has_fungal_acne=has_fungal_acne,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id") or fn_name,
                        "content": tool_out,
                    }
                )

        if not state.tools_used:
            return None
        # Reached max_iters with tool observations ready for final streaming synthesis
        return AgentRunResult(reply=None, messages=messages, state=state, stream_ready=True)
    except Exception as exc:
        log.warning("OpenRouter ReAct loop skipped: %s", exc)
        return None
    finally:
        if http_client is None:
            http.close()
