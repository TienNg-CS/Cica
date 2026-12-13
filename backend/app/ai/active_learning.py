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
import re
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import AiFeedbackRow
from ..scoring.kb import fold_vietnamese
from .knowledge import classify_intent, detect_actives, extract_profile_signals
from .ml_dupe_finder import _INCI_FUNCTIONAL_FAMILIES
from .ml_intent import INTENT_CLASSES, WEIGHTS_PATH as INTENT_WEIGHTS_PATH, get_intent_classifier
from .ml_rag_ltr import LTR_WEIGHTS_PATH, load_ltr_weights
from .rag_store import get_rag_store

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
    top_score = round(float(top_hits[0].get("score") or 0.0), 4) if top_hits else 0.0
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
    ltr_metrics = _read_json_metrics(LTR_WEIGHTS_PATH)
    after_ho = ltr_metrics.get("after_heldout") or {}

    overrides = load_active_learning_overrides()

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
            "feedback": feedback_stats,
        },
    }
