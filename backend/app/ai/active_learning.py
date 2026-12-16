"""Closed-Loop Active Learning, Failure Auto-Diagnosis & ML Telemetry Engine (Phase 3).

Bridges real user thumbs-up/down feedback (`ai_feedback`) back into the Phase-2
Supervised ML models (`ml_intent`, `ml_rag_ltr`) safely:
  1. Mines thumbs-down rows from SQLAlchemy `AiFeedbackRow` with PII masking & dedup.
  2. Auto-diagnoses root cause per turn (`refusal_false_positive`, `retrieval_miss`,
     `hallucinated_citation`, `intent_low_confidence`, `personalization_gap`, `other`).
  3. Reads human-verified overrides from `data/active_learning_overrides.json` so
     approved corrections flow straight into `scripts/train_ai_ml.py` with held-out gates.
  4. Exposes live ML & active-learning health metrics for `/ai/meta` and `/ai/ml/health`.
"""

from __future__ import annotations

import json
import logging
import random
import re
import threading
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import AiActiveLearningOverrideRow, AiFeedbackRow, AiMlArtifactRow
from ..scoring.kb import fold_vietnamese
from .knowledge import classify_intent, detect_actives, extract_profile_signals
from .ml_dupe_finder import _INCI_FUNCTIONAL_FAMILIES
from .ml_intent import (
    INTENT_CLASSES,
    WEIGHTS_PATH as INTENT_WEIGHTS_PATH,
    SupervisedIntentClassifier,
    get_intent_classifier,
    set_runtime_intent_classifier,
)
from .ml_rag_ltr import (
    DEFAULT_LTR_WEIGHTS,
    LTR_WEIGHTS_PATH,
    RagLtrWeights,
    get_runtime_ltr_metrics,
    load_ltr_weights,
    set_runtime_ltr_weights,
)
from .rag_store import get_rag_store

log = logging.getLogger(__name__)
OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
_RETRAIN_LOCK = threading.Lock()

OVERRIDES_PATH = Path(__file__).resolve().parent / "data" / "active_learning_overrides.json"

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?84|0)(?:[\s.\-]*\d){8,10}")
_CITE_TAG_RE = re.compile(r"\[((?:KB|DOC|ACT|PAIR|MATRIX)-[A-Za-z0-9#_-]+)\]")
_REFUSAL_MARKERS = (
    "ngoai pham vi",
    "chua co tai lieu doi chieu",
    "outside the scope",
    "outside my skincare knowledge",
)


def mask_pii(text: str) -> str:
    """Redact emails and phone numbers before exporting user turns for active learning."""
    s = _EMAIL_RE.sub("[EMAIL]", text or "")
    s = _PHONE_RE.sub("[PHONE]", s)
    return s.strip()


def load_active_learning_overrides(path: Path = OVERRIDES_PATH) -> dict[str, Any]:
    """Load human-reviewed active learning corrections (strictly schema-validated)."""
    empty: dict[str, Any] = {
        "version": 1,
        "intent_examples": [],
        "rag_pairs": [],
    }
    if not path.exists():
        return empty
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return empty

    valid_intents: list[dict[str, str]] = []
    for item in raw.get("intent_examples", []):
        if not isinstance(item, dict):
            continue
        q = str(item.get("query") or "").strip()
        lbl = str(item.get("label") or "").strip()
        if q and lbl in INTENT_CLASSES:
            valid_intents.append({"query": q, "label": lbl})

    valid_rag: list[dict[str, str]] = []
    for item in raw.get("rag_pairs", []):
        if not isinstance(item, dict):
            continue
        q = str(item.get("query") or "").strip()
        doc_id = str(item.get("expected_doc_id") or "").strip()
        if q and doc_id:
            valid_rag.append({"query": q, "expected_doc_id": doc_id})

    return {
        "version": int(raw.get("version", 1)),
        "intent_examples": valid_intents,
        "rag_pairs": valid_rag,
    }


def diagnose_feedback_turn(
    user_message: str,
    assistant_reply: str,
    reason: str | None = None,
) -> dict[str, Any]:
    """Classify the likely failure cluster of a thumbs-down turn using current AI modules."""
    clean_q = (user_message or "").strip()
    clean_reply = (assistant_reply or "").strip()
    folded_reply = fold_vietnamese(clean_reply)

    actives = detect_actives(clean_q)
    signals = extract_profile_signals(clean_q) if clean_q else {}
    rule_intent = classify_intent(clean_q, actives, signals) if clean_q else "unknown"

    clf = get_intent_classifier()
    ml_pred_label = None
    ml_pred_conf = 0.0
    if clf is not None and clean_q:
        pred = clf.predict(clean_q, active_count=len(actives))
        ml_pred_label = pred.label
        ml_pred_conf = pred.confidence

    rag = get_rag_store()
    rag_res = rag.search(clean_q, top_k=3, use_dense=False) if clean_q else {}
    top_hits = rag_res.get("hits") or []
    top_doc_id = top_hits[0].get("doc_id") if top_hits else None
    top_score = round(float(top_hits[0].get("rrf_score", top_hits[0].get("score", 0.0)) or 0.0), 4) if top_hits else 0.0
    sufficient_evidence = bool(rag_res.get("sufficient_evidence", False))

    # Check whether reply contains citation tags referencing nonexistent KB doc_ids
    known_doc_ids = {c.doc_id for c in rag.chunks} | {c.doc_id.split("#", 1)[0] for c in rag.chunks}
    cited_tags = set(_CITE_TAG_RE.findall(clean_reply))
    invalid_cites = sorted(
        t for t in cited_tags
        if t.startswith("KB-") and t not in known_doc_ids and t.split("#", 1)[0] not in known_doc_ids
    )

    is_refusal_reply = any(m in folded_reply for m in _REFUSAL_MARKERS)

    # Prioritized failure-cluster classification
    if invalid_cites:
        cluster = "hallucinated_citation"
        suggested_action = "Check prompt/citation post-filter and add regression case to eval_stress_loop.py"
    elif is_refusal_reply and (actives or (ml_pred_label and ml_pred_label != "out_of_scope" and ml_pred_conf >= 0.6)):
        cluster = "refusal_false_positive"
        suggested_action = "Add query to active_learning_overrides.json (intent_examples + rag_pairs) and retrain"
    elif reason == "missing_source" or (not cited_tags and not sufficient_evidence and rule_intent == "knowledge_qa"):
        cluster = "retrieval_miss"
        suggested_action = "Add (query, expected_doc_id) to active_learning_overrides.json rag_pairs and run train_ai_ml.py"
    elif reason == "not_personalized":
        cluster = "personalization_gap"
        suggested_action = "Verify user profile signals (skin_type/concerns/allergens) propagation in service.py"
    elif ml_pred_label and ml_pred_label != rule_intent and ml_pred_conf < 0.78:
        cluster = "intent_low_confidence"
        suggested_action = "Label true intent in active_learning_overrides.json intent_examples and retrain Softmax"
    else:
        cluster = "other"
        suggested_action = "Manual review needed; inspect user_message + assistant_reply excerpt"

    return {
        "cluster": cluster,
        "suggested_action": suggested_action,
        "rule_intent": rule_intent,
        "ml_intent": ml_pred_label,
        "ml_confidence": ml_pred_conf,
        "detected_actives_count": len(actives),
        "top_rag_doc_id": top_doc_id,
        "top_rag_score": top_score,
        "invalid_citations": invalid_cites,
    }


def mine_feedback_queue(
    session: Session,
    *,
    limit: int = 200,
    include_positive: bool = False,
) -> dict[str, Any]:
    """Mine thumbs-down feedback rows from DB, mask PII, deduplicate, and auto-diagnose."""
    stmt = select(AiFeedbackRow).order_by(AiFeedbackRow.created_at.desc()).limit(limit * 2)
    if not include_positive:
        stmt = select(AiFeedbackRow).where(AiFeedbackRow.rating < 0).order_by(AiFeedbackRow.created_at.desc()).limit(limit * 2)

    rows = list(session.scalars(stmt).all())
    seen_queries: set[str] = set()
    items: list[dict[str, Any]] = []
    cluster_counts: Counter[str] = Counter()

    for row in rows:
        masked_q = mask_pii(row.user_message or "")
        key = fold_vietnamese(masked_q)
        if not key or key in seen_queries:
            continue
        seen_queries.add(key)

        masked_reply = mask_pii(row.assistant_reply or "")
        diag = diagnose_feedback_turn(masked_q, masked_reply, reason=row.reason)
        cluster_counts[diag["cluster"]] += 1

        items.append(
            {
                "feedback_id": row.id,
                "rating": row.rating,
                "reason": row.reason,
                "comment": mask_pii(row.comment or "") if row.comment else None,
                "user_message": masked_q,
                "assistant_reply_excerpt": masked_reply[:280],
                "diagnosis": diag,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        )
        if len(items) >= limit:
            break

    return {
        "mined": len(items),
        "cluster_counts": dict(cluster_counts),
        "items": items,
    }


def _read_json_metrics(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return dict(data.get("metrics") or {})
    except Exception:
        return {}


def get_ml_health_summary(session: Session | None = None) -> dict[str, Any]:
    """Return live observability summary for Phase-2 ML models and Phase-3 Active Learning."""
    clf = get_intent_classifier()
    intent_metrics = (clf.metrics if clf is not None else {}) or _read_json_metrics(INTENT_WEIGHTS_PATH)

    ltr_weights = load_ltr_weights()
    ltr_metrics = get_runtime_ltr_metrics() or _read_json_metrics(LTR_WEIGHTS_PATH)
    after_ho = ltr_metrics.get("after_heldout") or {}

    overrides = load_merged_overrides(session)

    feedback_stats: dict[str, Any] = {
        "total": 0,
        "thumbs_up": 0,
        "thumbs_down": 0,
        "satisfaction_rate": 0.0,
    }
    if session is not None:
        try:
            rows = list(session.scalars(select(AiFeedbackRow)).all())
            total = len(rows)
            up = sum(1 for r in rows if r.rating == 1)
            down = sum(1 for r in rows if r.rating == -1)
            feedback_stats = {
                "total": total,
                "thumbs_up": up,
                "thumbs_down": down,
                "satisfaction_rate": round(up / total, 4) if total else 0.0,
            }
        except Exception:
            pass

    return {
        "intent_classifier": {
            "loaded": clf is not None,
            "classes": len(clf.classes) if clf is not None else 0,
            "vocab_size": len(clf.vocab) if clf is not None else 0,
            "trained_at": intent_metrics.get("trained_at"),
            "heldout_accuracy": intent_metrics.get("heldout_accuracy"),
            "heldout_macro_f1": intent_metrics.get("heldout_macro_f1"),
        },
        "rag_ltr": {
            "loaded": LTR_WEIGHTS_PATH.exists(),
            "trained_at": ltr_metrics.get("trained_at"),
            "gate_accepted_learned": ltr_metrics.get("gate_accepted_learned"),
            "heldout_recall_at_1": after_ho.get("recall_at_1"),
            "heldout_recall_at_3": after_ho.get("recall_at_3"),
            "heldout_mrr": after_ho.get("mrr"),
            "heldout_ndcg_at_3": after_ho.get("ndcg_at_3"),
            "active_weights": ltr_weights.to_dict(),
        },
        "dupe_svd": {
            "enabled": True,
            "svd_dim": 48,
            "functional_families": len(_INCI_FUNCTIONAL_FAMILIES),
        },
        "active_learning": {
            "overrides_path": str(OVERRIDES_PATH.name),
            "verified_intent_overrides": len(overrides["intent_examples"]),
            "verified_rag_overrides": len(overrides["rag_pairs"]),
            "db_backed": session is not None,
            "feedback": feedback_stats,
        },
    }


def _valid_kb_base_doc_ids() -> dict[str, str]:
    """Map base_doc_id -> title for non-ACT KB documents."""
    rag = get_rag_store()
    out: dict[str, str] = {}
    for c in rag.chunks:
        if not c.base_doc_id.startswith("ACT-") and c.base_doc_id not in out:
            out[c.base_doc_id] = c.title
    return out


def load_merged_overrides(
    session: Session | None = None,
    path: Path = OVERRIDES_PATH,
) -> dict[str, Any]:
    """Merge static JSON overrides with approved DB rows from `ai_active_learning_overrides`."""
    merged = load_active_learning_overrides(path)
    if session is None:
        return merged

    seen_intent = {fold_vietnamese(item["query"]) for item in merged["intent_examples"]}
    seen_rag = {fold_vietnamese(item["query"]) for item in merged["rag_pairs"]}
    try:
        rows = list(
            session.scalars(
                select(AiActiveLearningOverrideRow)
                .where(AiActiveLearningOverrideRow.approved.is_(True))
                .order_by(AiActiveLearningOverrideRow.id.asc())
            ).all()
        )
    except Exception:
        return merged

    for row in rows:
        q = mask_pii(row.query or "")
        key = fold_vietnamese(q)
        if not key:
            continue
        if row.kind == "intent_example" and row.target in INTENT_CLASSES and key not in seen_intent:
            merged["intent_examples"].append({"query": q, "label": row.target})
            seen_intent.add(key)
        elif row.kind == "rag_pair" and row.target and key not in seen_rag:
            merged["rag_pairs"].append({"query": q, "expected_doc_id": row.target})
            seen_rag.add(key)
    return merged


def add_override_to_db(
    session: Session,
    *,
    kind: str,
    query: str,
    target: str,
    source: str = "human",
    confidence: float = 1.0,
    feedback_id: int | None = None,
) -> dict[str, Any]:
    """Validate and persist an approved active-learning override row into DB."""
    clean_q = mask_pii(query or "")
    clean_target = (target or "").strip()
    if not clean_q:
        raise ValueError("query must not be empty")
    if kind == "intent_example":
        if clean_target not in INTENT_CLASSES:
            raise ValueError(f"invalid intent label: {clean_target}")
    elif kind == "rag_pair":
        valid_docs = _valid_kb_base_doc_ids()
        if clean_target not in valid_docs:
            raise ValueError(f"unknown KB base_doc_id: {clean_target}")
    else:
        raise ValueError(f"unsupported override kind: {kind}")

    folded_q = fold_vietnamese(clean_q)
    existing_rows = list(
        session.scalars(
            select(AiActiveLearningOverrideRow).where(AiActiveLearningOverrideRow.kind == kind)
        ).all()
    )
    for row in existing_rows:
        if fold_vietnamese(row.query or "") == folded_q:
            row.target = clean_target
            row.source = source
            row.confidence = float(confidence)
            row.approved = True
            if feedback_id is not None:
                row.feedback_id = feedback_id
            session.commit()
            return {"id": row.id, "status": "updated", "kind": kind, "query": clean_q, "target": clean_target}

    row = AiActiveLearningOverrideRow(
        kind=kind,
        query=clean_q,
        target=clean_target,
        source=source,
        confidence=float(confidence),
        feedback_id=feedback_id,
        approved=True,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": row.id, "status": "created", "kind": kind, "query": clean_q, "target": clean_target}


def judge_feedback_for_override(
    item: dict[str, Any],
    *,
    min_confidence: float = 0.85,
    client: httpx.Client | None = None,
    timeout: float = 20.0,
) -> dict[str, Any] | None:
    """Use OpenRouter LLM-as-a-Judge to safely propose verified intent / KB doc labels for a 👎 turn."""
    if not settings.openrouter_api_key:
        return None

    kb_catalog = _valid_kb_base_doc_ids()
    catalog_lines = "\n".join(f"- {doc_id}: {title}" for doc_id, title in sorted(kb_catalog.items()))
    diag = item.get("diagnosis") or {}
    prompt = (
        "You are a strict Skincare AI Active-Learning Judge.\n"
        "A user clicked thumbs-down on a skincare assistant turn. Decide whether this turn reveals a clear, "
        "unambiguous intent or RAG document-retrieval error that should be added to supervised training.\n\n"
        f"User query: {item.get('user_message', '')}\n"
        f"Feedback reason: {item.get('reason') or 'unspecified'}\n"
        f"User comment: {item.get('comment') or '(none)'}\n"
        f"Auto-diagnosis cluster: {diag.get('cluster')} | rule_intent={diag.get('rule_intent')} "
        f"| ml_intent={diag.get('ml_intent')} ({diag.get('ml_confidence')}) | top_rag={diag.get('top_rag_doc_id')}\n"
        f"Assistant reply excerpt: {item.get('assistant_reply_excerpt', '')}\n\n"
        f"Valid intent_label values: {', '.join(INTENT_CLASSES)}\n"
        f"Valid expected_doc_id values:\n{catalog_lines}\n\n"
        "Rules:\n"
        "- Set accept=false if the user feedback looks spammy, ambiguous, or is only about tone/style.\n"
        "- NEVER invent a doc_id or intent_label outside the valid lists.\n"
        "- Return ONLY compact JSON:\n"
        '{"accept": true, "confidence": 0.92, "intent_label": "knowledge_qa", "expected_doc_id": "KB-TRBL-01", "reason": "short reason"}'
    )
    http = client or httpx.Client(timeout=timeout)
    try:
        resp = http.post(
            OPENROUTER_CHAT_URL,
            json={
                "model": settings.ai_chat_model,
                "messages": [
                    {"role": "system", "content": "Return ONLY valid JSON. Be conservative; reject ambiguous feedback."},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 220,
                "temperature": 0.0,
            },
            headers={
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                "HTTP-Referer": settings.frontend_url,
                "X-Title": "SkinRoutine Active Learning Judge",
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            log.warning("Active-learning judge returned HTTP %s", resp.status_code)
            return None
        raw = resp.json()["choices"][0]["message"]["content"].strip()
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            return None
        parsed = json.loads(m.group(0))
        accept = bool(parsed.get("accept", False))
        conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.0))))
        intent_lbl = str(parsed.get("intent_label") or "").strip() or None
        doc_id = str(parsed.get("expected_doc_id") or "").strip() or None
        if intent_lbl not in INTENT_CLASSES:
            intent_lbl = None
        if doc_id not in kb_catalog:
            doc_id = None
        if not accept or conf < min_confidence or (intent_lbl is None and doc_id is None):
            return {
                "accepted": False,
                "confidence": round(conf, 4),
                "intent_label": intent_lbl,
                "expected_doc_id": doc_id,
                "reason": str(parsed.get("reason") or "")[:180],
            }
        return {
            "accepted": True,
            "confidence": round(conf, 4),
            "intent_label": intent_lbl,
            "expected_doc_id": doc_id,
            "reason": str(parsed.get("reason") or "")[:180],
        }
    except Exception as exc:
        log.warning("Active-learning judge call failed: %s", exc)
        return None
    finally:
        if client is None:
            http.close()


def _upsert_artifact(session: Session, name: str, payload: dict[str, Any], metrics: dict[str, Any]) -> None:
    existing = session.get(AiMlArtifactRow, name)
    if existing is None:
        session.add(AiMlArtifactRow(name=name, payload=payload, metrics=metrics))
    else:
        existing.payload = payload
        existing.metrics = metrics
    session.commit()


def hydrate_ml_artifacts_from_db(session: Session) -> dict[str, bool]:
    """Load latest DB-persisted ML weights into RAM (survives ephemeral Render restarts)."""
    loaded = {"ml_intent": False, "ml_rag_ltr": False}
    try:
        intent_row = session.get(AiMlArtifactRow, "ml_intent")
        if intent_row and isinstance(intent_row.payload, dict):
            clf = SupervisedIntentClassifier.from_payload(intent_row.payload)
            if clf is not None:
                set_runtime_intent_classifier(clf)
                loaded["ml_intent"] = True
        ltr_row = session.get(AiMlArtifactRow, "ml_rag_ltr")
        if ltr_row and isinstance(ltr_row.payload, dict):
            w = ltr_row.payload.get("weights") or ltr_row.payload
            weights = RagLtrWeights(
                heading_weight=float(w.get("heading_weight", DEFAULT_LTR_WEIGHTS.heading_weight)),
                phrase_weight=float(w.get("phrase_weight", DEFAULT_LTR_WEIGHTS.phrase_weight)),
                question_weight=float(w.get("question_weight", DEFAULT_LTR_WEIGHTS.question_weight)),
                lexical_rrf_weight=float(w.get("lexical_rrf_weight", DEFAULT_LTR_WEIGHTS.lexical_rrf_weight)),
                ngram_rrf_weight=float(w.get("ngram_rrf_weight", DEFAULT_LTR_WEIGHTS.ngram_rrf_weight)),
                tag_boost_per_overlap=float(w.get("tag_boost_per_overlap", DEFAULT_LTR_WEIGHTS.tag_boost_per_overlap)),
                tag_boost_cap=float(w.get("tag_boost_cap", DEFAULT_LTR_WEIGHTS.tag_boost_cap)),
                non_active_doc_boost=float(w.get("non_active_doc_boost", DEFAULT_LTR_WEIGHTS.non_active_doc_boost)),
                rrf_k=int(w.get("rrf_k", DEFAULT_LTR_WEIGHTS.rrf_k)),
            )
            set_runtime_ltr_weights(weights, metrics=ltr_row.metrics or {})
            loaded["ml_rag_ltr"] = True
    except Exception as exc:
        log.warning("Could not hydrate ML artifacts from DB: %s", exc)
    return loaded


def run_active_learning_retrain(
    session: Session,
    *,
    auto_judge: bool = True,
    min_confidence: float = 0.85,
    max_judge: int = 15,
    dry_run: bool = False,
    seed: int = 42,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Closed-loop API retrain: mine 👎 feedback -> optional LLM Judge -> held-out gated retrain -> DB + hot-reload."""
    if not _RETRAIN_LOCK.acquire(blocking=False):
        return {"status": "busy", "detail": "A retrain job is already running."}
    try:
        judged_items: list[dict[str, Any]] = []
        accepted_new = 0

        if auto_judge and settings.openrouter_api_key:
            queue = mine_feedback_queue(session, limit=max(max_judge * 2, 30))
            existing_rows = list(session.scalars(select(AiActiveLearningOverrideRow)).all())
            already_labeled = {fold_vietnamese(r.query or "") for r in existing_rows}

            for item in queue["items"]:
                if len(judged_items) >= max_judge:
                    break
                q = item.get("user_message") or ""
                if not q or fold_vietnamese(q) in already_labeled:
                    continue
                verdict = judge_feedback_for_override(item, min_confidence=min_confidence, client=client)
                if verdict is None:
                    continue
                judged_items.append({"feedback_id": item["feedback_id"], "query": q, **verdict})
                if verdict["accepted"] and not dry_run:
                    if verdict["intent_label"]:
                        add_override_to_db(
                            session,
                            kind="intent_example",
                            query=q,
                            target=verdict["intent_label"],
                            source="llm_judge",
                            confidence=verdict["confidence"],
                            feedback_id=item["feedback_id"],
                        )
                        accepted_new += 1
                    if verdict["expected_doc_id"]:
                        add_override_to_db(
                            session,
                            kind="rag_pair",
                            query=q,
                            target=verdict["expected_doc_id"],
                            source="llm_judge",
                            confidence=verdict["confidence"],
                            feedback_id=item["feedback_id"],
                        )
                        accepted_new += 1
                    already_labeled.add(fold_vietnamese(q))

        merged = load_merged_overrides(session)
        if dry_run:
            return {
                "status": "dry_run",
                "judged_count": len(judged_items),
                "judged": judged_items,
                "total_intent_overrides": len(merged["intent_examples"]),
                "total_rag_overrides": len(merged["rag_pairs"]),
            }

        from scripts.train_ai_ml import run_intent_training, run_rag_ltr_training

        rng = random.Random(seed)
        intent_res = run_intent_training(rng, overrides=merged, persist_to_disk=False)
        ltr_res = run_rag_ltr_training(rng, overrides=merged, persist_to_disk=False)

        hot_reloaded = {"ml_intent": False, "ml_rag_ltr": False}
        if intent_res.get("gate_passed"):
            clf = intent_res["classifier"]
            _upsert_artifact(session, "ml_intent", clf.to_payload(), intent_res["metrics"])
            set_runtime_intent_classifier(clf)
            hot_reloaded["ml_intent"] = True

        if ltr_res["metrics"].get("gate_accepted_learned"):
            w_obj = ltr_res["weights_obj"]
            payload = {"version": 1, "weights": w_obj.to_dict(), "metrics": ltr_res["metrics"]}
            _upsert_artifact(session, "ml_rag_ltr", payload, ltr_res["metrics"])
            set_runtime_ltr_weights(w_obj, metrics=ltr_res["metrics"])
            hot_reloaded["ml_rag_ltr"] = True

        return {
            "status": "completed",
            "judged_count": len(judged_items),
            "accepted_new_overrides": accepted_new,
            "total_intent_overrides": len(merged["intent_examples"]),
            "total_rag_overrides": len(merged["rag_pairs"]),
            "intent": {
                "gate_passed": intent_res.get("gate_passed"),
                "heldout_accuracy": intent_res["metrics"].get("heldout_accuracy"),
                "heldout_macro_f1": intent_res["metrics"].get("heldout_macro_f1"),
                "active_learning_examples_merged": intent_res["metrics"].get("active_learning_examples_merged"),
            },
            "rag_ltr": {
                "gate_accepted_learned": ltr_res["metrics"].get("gate_accepted_learned"),
                "after_heldout": ltr_res["metrics"].get("after_heldout"),
                "active_learning_pairs_merged": ltr_res["metrics"].get("active_learning_pairs_merged"),
            },
            "hot_reloaded": hot_reloaded,
        }
    finally:
        _RETRAIN_LOCK.release()
