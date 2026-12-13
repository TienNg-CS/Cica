"""Dedicated Dense Semantic Product Ranker for the 969+ SKU Catalog (SQL-First -> Semantic Re-rank).

Kept strictly separate from the 165-chunk PubMed RAG knowledge store so volatile catalog data
never pollutes scientific Q&A, while hard SQL filters (price, category, Skin Quiz allergies,
free-from flags) ALWAYS run first before semantic re-ranking.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

import httpx

from .. import catalog, labels as L
from ..config import settings
from ..models import Product
from ..scoring.analysis import ProductAnalysis

log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"
PRODUCT_EMBED_CACHE_PATH = DATA_DIR / ".product_embeddings_cache.json"
OPENROUTER_EMBED_URL = "https://openrouter.ai/api/v1/embeddings"
PRODUCT_DENSE_RETRY_AFTER_S = 300.0


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na > 0.0 and nb > 0.0 else 0.0


def _product_embed_text(product: Product, analysis: ProductAnalysis) -> str:
    """Concise semantic card summarizing product attributes for multilingual dense embedding."""
    cat_lbl = L.CATEGORY.get(product.category, (product.category.value, product.category.value))
    cat_vi = cat_lbl[0] if isinstance(cat_lbl, tuple) else str(cat_lbl)
    tex_txt = product.texture.value if product.texture else "standard"
    skins = ", ".join(s.value for s in product.skin_types) if product.skin_types else "all skin types"
    acts = ", ".join(
        (L.ACTIVE[c][0] if isinstance(L.ACTIVE.get(c), tuple) else c.value)
        for c in sorted(analysis.active_classes, key=lambda x: x.value)
    ) or "gentle basic"
    flags = catalog.flags_of(analysis)
    free_notes: list[str] = []
    if "fragrance" not in flags:
        free_notes.append("không hương liệu fragrance-free")
    if "drying_alcohol" not in flags:
        free_notes.append("không cồn khô alcohol-free")
    if "comedogenic" not in flags:
        free_notes.append("không bít tắc non-comedogenic")
    free_txt = ", ".join(free_notes) if free_notes else "standard formula"
    return (
        f"{product.brand} {product.name} | {cat_vi} ({product.category.value}) | "
        f"texture: {tex_txt} | skin: {skins} | actives: {acts} | {free_txt}"
    )


class ProductSemanticRanker:
    """In-memory dense vector index for catalog products with SHA-256 disk cache & TTL query cache."""

    def __init__(self) -> None:
        self._vectors: dict[str, list[float]] | None = None
        self._fingerprint: str | None = None
        self._lock = threading.Lock()
        self._building = False
        self._failed_at: float | None = None
        self._q_cache: OrderedDict[tuple[str, str], tuple[float, list[float]]] = OrderedDict()
        self._q_ttl_s = 900.0
        self._q_maxsize = 256

    def reset_for_tests(self) -> None:
        with self._lock:
            self._vectors = None
            self._fingerprint = None
            self._building = False
            self._failed_at = None
            self._q_cache.clear()

    @property
    def ready(self) -> bool:
        return self._vectors is not None and len(self._vectors) > 0

    def _cooling_down(self) -> bool:
        return self._failed_at is not None and (time.monotonic() - self._failed_at) < PRODUCT_DENSE_RETRY_AFTER_S

    def _compute_fingerprint(self, items: list[tuple[Product, ProductAnalysis]]) -> str:
        h = hashlib.sha256()
        h.update(settings.ai_embedding_model.encode("utf-8"))
        for p, _ in sorted(items, key=lambda kv: kv[0].id):
            h.update(p.id.encode("utf-8"))
            h.update(p.name.encode("utf-8"))
        return h.hexdigest()[:20]

    def _fetch_embeddings(
        self,
        texts: list[str],
        *,
        client: httpx.Client | None = None,
        timeout: float = 25.0,
    ) -> list[list[float]] | None:
        if not settings.openrouter_api_key or not settings.ai_embedding_model:
            return None
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "HTTP-Referer": settings.frontend_url,
            "X-Title": "SkinRoutine Product Semantic Ranker",
        }
        http = client or httpx.Client(timeout=timeout)
        try:
            vectors: list[list[float]] = []
            for i in range(0, len(texts), 64):
                batch = texts[i : i + 64]
                resp = http.post(
                    OPENROUTER_EMBED_URL,
                    json={"model": settings.ai_embedding_model, "input": batch, "encoding_format": "float"},
                    headers=headers,
                    timeout=timeout,
                )
                if resp.status_code != 200:
                    log.warning("Product semantic embeddings returned HTTP %s", resp.status_code)
                    self._failed_at = time.monotonic()
                    return None
                data = resp.json().get("data", [])
                if len(data) != len(batch):
                    self._failed_at = time.monotonic()
                    return None
                data_sorted = sorted(data, key=lambda x: x.get("index", 0))
                vectors.extend(item["embedding"] for item in data_sorted)
            return vectors
        except Exception as exc:
            log.warning("Product semantic embeddings unavailable, falling back to SQL fit score: %s", exc)
            self._failed_at = time.monotonic()
            return None
        finally:
            if client is None:
                http.close()

    def try_load_cache(self, items: list[tuple[Product, ProductAnalysis]] | None = None) -> bool:
        if self._vectors is not None and (items is None or self._fingerprint == self._compute_fingerprint(items)):
            return True
        if not PRODUCT_EMBED_CACHE_PATH.exists():
            return False
        try:
            cached = json.loads(PRODUCT_EMBED_CACHE_PATH.read_text(encoding="utf-8"))
            vecs = cached.get("vectors")
            if not isinstance(vecs, dict) or not vecs:
                return False
            if items is not None:
                fp = self._compute_fingerprint(items)
                if cached.get("fingerprint") != fp:
                    return False
                self._fingerprint = fp
            else:
                if cached.get("model") != settings.ai_embedding_model:
                    return False
                self._fingerprint = cached.get("fingerprint")
            self._vectors = vecs
            return True
        except Exception:
            return False

    def build_index(
        self,
        items: list[tuple[Product, ProductAnalysis]],
        *,
        client: httpx.Client | None = None,
    ) -> bool:
        if not items or not settings.openrouter_api_key or not settings.ai_embedding_model:
            return False
        if self.try_load_cache(items):
            return True
        ordered = sorted(items, key=lambda kv: kv[0].id)
        fp = self._compute_fingerprint(ordered)
        texts = [_product_embed_text(p, a) for p, a in ordered]
        vecs = self._fetch_embeddings(texts, client=client)
        if not vecs or len(vecs) != len(ordered):
            return False
        vec_map = {p.id: v for (p, _), v in zip(ordered, vecs)}
        self._vectors = vec_map
        self._fingerprint = fp
        try:
            PRODUCT_EMBED_CACHE_PATH.write_text(
                json.dumps({"fingerprint": fp, "model": settings.ai_embedding_model, "vectors": vec_map}),
                encoding="utf-8",
            )
        except Exception as exc:
            log.warning("Could not write product embedding cache: %s", exc)
        return True

    def _ensure_index(
        self,
        items: list[tuple[Product, ProductAnalysis]],
        *,
        client: httpx.Client | None = None,
    ) -> dict[str, list[float]] | None:
        if not settings.openrouter_api_key or not settings.ai_embedding_model:
            return None
        if self._cooling_down():
            return None
        if self.try_load_cache(items):
            return self._vectors
        with self._lock:
            if self._building:
                return None
            self._building = True

        def _bg() -> None:
            try:
                self.build_index(items, client=client)
            finally:
                self._building = False

        threading.Thread(target=_bg, name="product-semantic-index", daemon=True).start()
        return None

    def score_candidates(
        self,
        query: str,
        candidates: list[tuple[Product, ProductAnalysis]],
        all_items: list[tuple[Product, ProductAnalysis]],
        *,
        client: httpx.Client | None = None,
    ) -> dict[str, float]:
        """Return {product_id: cosine_similarity} for SQL-filtered candidates, or {} if unavailable."""
        if not candidates or not settings.openrouter_api_key or not settings.ai_embedding_model:
            return {}
        vec_map = self._ensure_index(all_items, client=client)
        if not vec_map:
            return {}
        norm_q = re.sub(r"\s+", " ", query.strip().lower())
        q_key = (settings.ai_embedding_model, norm_q)
        now = time.monotonic()
        qv: list[float] | None = None
        with self._lock:
            entry = self._q_cache.get(q_key)
            if entry is not None:
                ts, cached_v = entry
                if now - ts <= self._q_ttl_s:
                    self._q_cache.move_to_end(q_key)
                    qv = cached_v
                else:
                    del self._q_cache[q_key]
        if qv is None:
            fetched = self._fetch_embeddings([query], client=client, timeout=8.0)
            if not fetched or len(fetched) != 1:
                return {}
            qv = fetched[0]
            with self._lock:
                self._q_cache[q_key] = (now, qv)
                self._q_cache.move_to_end(q_key)
                while len(self._q_cache) > self._q_maxsize:
                    self._q_cache.popitem(last=False)

        scores: dict[str, float] = {}
        for p, _ in candidates:
            pv = vec_map.get(p.id)
            if pv is not None:
                scores[p.id] = _cosine(qv, pv)
        return scores


_RANKER = ProductSemanticRanker()


def get_product_semantic_ranker() -> ProductSemanticRanker:
    return _RANKER
