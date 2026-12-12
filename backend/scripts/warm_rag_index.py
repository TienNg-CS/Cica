"""Pre-build the dense embedding cache (.embeddings_cache.json) and verify live Cross-Encoder Reranking.

Usage (from backend/):
    python scripts/warm_rag_index.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.product_semantic import PRODUCT_EMBED_CACHE_PATH, get_product_semantic_ranker  # noqa: E402
from app.ai.rag_store import (  # noqa: E402
    CROSS_ENCODER_PROVIDERS,
    EMBED_CACHE_PATH,
    cross_encoder_rerank,
    get_rag_store,
    resolve_rerank_provider,
)
from app.config import settings  # noqa: E402
from app import repository  # noqa: E402
from app.scoring import analyze  # noqa: E402


def main() -> int:
    rag = get_rag_store()
    print(f"Loaded RAG corpus: {len(rag.chunks)} chunks")
    print(f"Embedding model:   {settings.ai_embedding_model or '(disabled)'}")
    print(f"OpenRouter key:    {'configured' if settings.openrouter_api_key else 'MISSING'}")
    print(f"Rerank provider:   {resolve_rerank_provider()}")

    if settings.openrouter_api_key and settings.ai_embedding_model:
        t0 = time.perf_counter()
        ok = rag.build_dense_index()
        dt = time.perf_counter() - t0
        if ok:
            print(f"[OK] Dense index ready in {dt:.2f}s -> {EMBED_CACHE_PATH}")
        else:
            print(f"[WARN] Dense index build failed after {dt:.2f}s (check OPENROUTER_API_KEY / AI_EMBEDDING_MODEL).")

        # Also pre-build the dedicated Product Semantic Ranker cache (SQL-first -> Dense re-rank)
        seed_products = repository.load_seed()
        analyzed_products = [(p, analyze(p)) for p in seed_products]
        t_prod = time.perf_counter()
        ok_prod = get_product_semantic_ranker().build_index(analyzed_products)
        dt_prod = time.perf_counter() - t_prod
        if ok_prod:
            print(f"[OK] Product semantic index ready ({len(analyzed_products)} SKUs) in {dt_prod:.2f}s -> {PRODUCT_EMBED_CACHE_PATH}")
        else:
            print(f"[WARN] Product semantic index build failed after {dt_prod:.2f}s.")
    else:
        print("[SKIP] Set OPENROUTER_API_KEY and AI_EMBEDDING_MODEL in backend/.env to enable dense embeddings.")

    sample_q = "Phân biệt đẩy mụn purging với kích ứng breakout"
    res = rag.search(sample_q, top_k=10, use_dense=True)
    print(
        f"Hybrid search smoke test: dense_used={res['dense_used']}, "
        f"hits={len(res['hits'])}, top1={res['hits'][0]['doc_id'] if res['hits'] else 'NONE'}"
    )

    provider = resolve_rerank_provider()
    if provider in CROSS_ENCODER_PROVIDERS and res["hits"]:
        t0 = time.perf_counter()
        reranked, used = cross_encoder_rerank(sample_q, res["hits"], top_n=3)
        dt = time.perf_counter() - t0
        if used:
            scores = ", ".join(f"{h['doc_id']} ({h.get('rerank_score')})" for h in reranked)
            print(f"[OK] Cross-Encoder ({used}) reranked top-3 in {dt:.2f}s: {scores}")
        else:
            print(f"[WARN] Cross-Encoder ({provider}) call failed after {dt:.2f}s; fell back to RRF.")
    elif provider == "llm":
        print("[INFO] Rerank provider is 'llm' (OpenRouter chat). Set COHERE_API_KEY or JINA_API_KEY for a true Cross-Encoder.")
    else:
        print("[SKIP] Cross-Encoder Reranker is off. Set COHERE_API_KEY or JINA_API_KEY in backend/.env to enable it.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
