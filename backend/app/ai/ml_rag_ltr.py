"""Supervised Learning-to-Rank (LTR) Weight Optimizer for Hybrid RAG Retrieval.

Replaces hand-tuned lexical/fusion constants in `rag_store.py` with supervised
weights learned via bounded Pairwise RankNet / Coordinate Ascent over labeled
`(query, relevant_base_doc_id)` pairs (with strict train/held-out validation).

Weights are stored transparently as JSON (`ml_rag_ltr_weights.json`) and bounded
within clinically safe intervals so retrieval remains stable and interpretable.
"""

from __future__ import annotations

import functools
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

LTR_WEIGHTS_PATH = Path(__file__).resolve().parent / "data" / "ml_rag_ltr_weights.json"


@dataclass(frozen=True)
class RagLtrWeights:
    heading_weight: float = 0.9
    phrase_weight: float = 0.7
    question_weight: float = 0.9
    lexical_rrf_weight: float = 1.6
    ngram_rrf_weight: float = 0.5
    tag_boost_per_overlap: float = 0.0012
    tag_boost_cap: float = 0.0040
    non_active_doc_boost: float = 0.0022
    rrf_k: int = 10

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


DEFAULT_LTR_WEIGHTS = RagLtrWeights()

# Safe optimization bounds so learned parameters stay interpretable & non-degenerate
PARAM_BOUNDS: dict[str, tuple[float, float]] = {
    "heading_weight": (0.3, 2.5),
    "phrase_weight": (0.2, 2.0),
    "question_weight": (0.3, 2.5),
    "lexical_rrf_weight": (1.0, 2.6),
    "ngram_rrf_weight": (0.15, 1.2),
    "tag_boost_per_overlap": (0.0004, 0.0030),
    "non_active_doc_boost": (0.0005, 0.0050),
}


_RUNTIME_LTR_WEIGHTS: RagLtrWeights | None = None
_RUNTIME_LTR_METRICS: dict[str, Any] = {}


def set_runtime_ltr_weights(
    weights: RagLtrWeights | None,
    metrics: dict[str, Any] | None = None,
) -> None:
    """Hot-reload in-memory LTR weights (e.g. hydrated from DB or after API retrain)."""
    global _RUNTIME_LTR_WEIGHTS, _RUNTIME_LTR_METRICS
    _RUNTIME_LTR_WEIGHTS = weights
    _RUNTIME_LTR_METRICS = dict(metrics or {})
    load_ltr_weights.cache_clear()


def get_runtime_ltr_metrics() -> dict[str, Any]:
    return dict(_RUNTIME_LTR_METRICS)


@functools.lru_cache(maxsize=1)
def load_ltr_weights(path: Path = LTR_WEIGHTS_PATH) -> RagLtrWeights:
    if _RUNTIME_LTR_WEIGHTS is not None and path == LTR_WEIGHTS_PATH:
        return _RUNTIME_LTR_WEIGHTS
    if not path.exists():
        return DEFAULT_LTR_WEIGHTS
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        w = data.get("weights") or data
        return RagLtrWeights(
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
    except Exception:
        return DEFAULT_LTR_WEIGHTS


def reset_ltr_weights_cache() -> None:
    global _RUNTIME_LTR_WEIGHTS, _RUNTIME_LTR_METRICS
    _RUNTIME_LTR_WEIGHTS = None
    _RUNTIME_LTR_METRICS = {}
    load_ltr_weights.cache_clear()


def save_ltr_weights(
    weights: RagLtrWeights,
    metrics: dict[str, Any],
    path: Path = LTR_WEIGHTS_PATH,
) -> None:
    payload = {
        "version": 1,
        "weights": weights.to_dict(),
        "metrics": metrics,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def precompute_query_features(
    rag_store: Any,
    labeled_queries: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    """Precompute per-query sparse component arrays once so LTR optimization runs in milliseconds."""
    from ..scoring.kb import fold_vietnamese
    from .rag_store import (
        EN_BRIDGE,
        SAFETY_CUES,
        SAFETY_HEADINGS,
        SAFETY_WEIGHT,
        SYNONYM_EXPANSIONS,
        _char_ngrams,
        _cosine_sparse,
        _cue_in,
        _expand_query,
        _is_reference_section,
        _phrases,
        _REFERENCE_QUERY,
        _tokenize,
    )

    precomputed: list[dict[str, Any]] = []
    tag_token_sets = [set(_tokenize(" ".join(c.tags) + " " + c.title)) for c in rag_store.chunks]
    is_non_act = np.array([c.doc_type != "actives_and_layering" for c in rag_store.chunks], dtype=np.float32)
    is_ref_sec = np.array([_is_reference_section(c.section) for c in rag_store.chunks], dtype=bool)
    is_safety_sec = np.array([c.section.lower().startswith(SAFETY_HEADINGS) for c in rag_store.chunks], dtype=bool)
    base_ids = [c.base_doc_id for c in rag_store.chunks]

    for query, target_doc in labeled_queries:
        expanded = _expand_query(query)
        q_tokens = _tokenize(expanded)
        raw_q_tokens = set(_tokenize(query))
        folded_q = fold_vietnamese(query)

        bm25 = np.asarray(rag_store._bm25_scores(q_tokens), dtype=np.float32)
        q_phrases = _phrases(query)
        for cue, exp in [*SYNONYM_EXPANSIONS, *EN_BRIDGE]:
            if _cue_in(cue, folded_q):
                q_phrases += _phrases(exp)
        heading = np.asarray(rag_store.heading_index.scores(q_tokens), dtype=np.float32)
        phrase = np.asarray(rag_store.phrase_index.scores(q_phrases), dtype=np.float32)
        asked = np.asarray(rag_store.question_index.scores([*q_tokens, *q_phrases], b=0.4), dtype=np.float32)

        q_ng = _char_ngrams(expanded)
        q_ng_norm = math.sqrt(sum(v * v for v in q_ng.values()))
        ngram = np.asarray(
            [_cosine_sparse(q_ng, q_ng_norm, c.ngram_tf, c.ngram_norm) for c in rag_store.chunks],
            dtype=np.float32,
        )
        overlaps = np.asarray([len(raw_q_tokens & tt) for tt in tag_token_sets], dtype=np.float32)

        wants_sources = _REFERENCE_QUERY.search(folded_q) is not None
        asks_safety = any(_cue_in(cue, folded_q) for cue in SAFETY_CUES)
        sec_mult = np.ones(rag_store.N, dtype=np.float32)
        if not wants_sources:
            sec_mult[is_ref_sec] *= 0.5
        if not asks_safety:
            sec_mult[is_safety_sec] *= SAFETY_WEIGHT

        precomputed.append(
            {
                "query": query,
                "target": target_doc,
                "bm25": bm25,
                "heading": heading,
                "phrase": phrase,
                "asked": asked,
                "ngram": ngram,
                "overlaps": overlaps,
                "is_non_act": is_non_act,
                "sec_mult": sec_mult,
                "base_ids": base_ids,
            }
        )
    return precomputed


def evaluate_ltr_weights(
    precomputed: list[dict[str, Any]],
    w: RagLtrWeights,
) -> dict[str, float]:
    """Compute Recall@1, Recall@3, MRR, and NDCG@3 using exact Hybrid RRF formula."""
    r1 = 0
    r3 = 0
    mrr_sum = 0.0
    ndcg3_sum = 0.0

    for item in precomputed:
        bm25 = item["bm25"]
        lexical = bm25 + w.heading_weight * item["heading"] + w.phrase_weight * item["phrase"] + w.question_weight * item["asked"]
        ngram = item["ngram"]
        n = len(bm25)

        b_order = np.argsort(-lexical)
        n_order = np.argsort(-ngram)
        scores = np.zeros(n, dtype=np.float32)
        for rank, idx in enumerate(b_order[:25]):
            if lexical[idx] > 0:
                scores[idx] += w.lexical_rrf_weight / (rank + w.rrf_k)
        for rank, idx in enumerate(n_order[:25]):
            if ngram[idx] > 0.05:
                scores[idx] += w.ngram_rrf_weight / (rank + w.rrf_k)

        scores += np.where((item["is_non_act"] > 0) & (bm25 >= 2.0), w.non_active_doc_boost, 0.0)
        scores += np.where(
            (item["overlaps"] > 0) & (bm25 > 0),
            np.minimum(w.tag_boost_cap, w.tag_boost_per_overlap * item["overlaps"]),
            0.0,
        )
        scores *= item["sec_mult"]

        ranked = np.argsort(-scores)
        target = item["target"]
        base_ids = item["base_ids"]

        # Deduplicate per-doc rank matching RagStore's diversity cap (max 2 per doc, max 2 ACT)
        top_docs: list[str] = []
        act_cnt = 0
        doc_cnt: dict[str, int] = {}
        for idx in ranked:
            if len(top_docs) >= 5:
                break
            bid = base_ids[int(idx)]
            if bid.startswith("ACT-"):
                if act_cnt >= 2:
                    continue
                act_cnt += 1
            else:
                if doc_cnt.get(bid, 0) >= 2:
                    continue
                doc_cnt[bid] = doc_cnt.get(bid, 0) + 1
            top_docs.append(bid)

        best_rank = None
        for rank_i, bid in enumerate(top_docs, 1):
            if bid == target:
                best_rank = rank_i
                break
        if best_rank is not None:
            if best_rank == 1:
                r1 += 1
            if best_rank <= 3:
                r3 += 1
                ndcg3_sum += 1.0 / math.log2(best_rank + 1.0)
            mrr_sum += 1.0 / best_rank

    total = max(1, len(precomputed))
    return {
        "n": len(precomputed),
        "recall_at_1": round(r1 / total, 4),
        "recall_at_3": round(r3 / total, 4),
        "mrr": round(mrr_sum / total, 4),
        "ndcg_at_3": round(ndcg3_sum / total, 4),
    }


def optimize_ltr_weights(
    train_precomputed: list[dict[str, Any]],
    *,
    init_weights: RagLtrWeights = DEFAULT_LTR_WEIGHTS,
    rounds: int = 3,
) -> RagLtrWeights:
    """Coordinate-Ascent LTR directly maximizing smooth MRR + NDCG@3 + Recall@1 on train set."""
    cur = dict(init_weights.to_dict())

    def _obj(params: dict[str, Any]) -> float:
        m = evaluate_ltr_weights(train_precomputed, RagLtrWeights(**params))
        return 0.50 * m["mrr"] + 0.30 * m["ndcg_at_3"] + 0.20 * m["recall_at_1"]

    best_score = _obj(cur)

    for _ in range(rounds):
        improved = False
        for key, (lo, hi) in PARAM_BOUNDS.items():
            grid = np.linspace(lo, hi, 9)
            best_val = cur[key]
            for cand_v in grid:
                trial = dict(cur)
                trial[key] = round(float(cand_v), 5)
                sc = _obj(trial)
                if sc > best_score + 1e-6:
                    best_score = sc
                    best_val = trial[key]
                    improved = True
            cur[key] = best_val
        if not improved:
            break

    return RagLtrWeights(**cur)
