"""Hybrid RAG Knowledge Store (Parent-Child Markdown Chunking + BM25 + Char-Ngram + OpenRouter Embeddings + RRF).

Follows the 7-layer RAG architecture:
  1. Ingestion: Markdown KB docs (kb_docs/*.md) + 55-active reference table.
  2. Parent-Child Chunking: Section-level child chunks with Contextual Prefix
     plus parent safety summary preservation so contraindications are never dropped.
  3. Sparse Retrieval: Accent-folded BM25 + char 3-4-gram TF-IDF (works offline).
  4. Dense Retrieval: OpenRouter /api/v1/embeddings with sha256 drift-checked cache
     (gracefully optional when OPENROUTER_API_KEY is unset).
  5. Fusion & Rerank: Reciprocal Rank Fusion (k=60) + metadata boost + optional LLM rerank.
  6. Grounding & Refusal: Relevance threshold detects out-of-corpus queries to prevent hallucination.
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from ..config import settings
from ..scoring.kb import fold_vietnamese
from .solver import KnowledgeBase, load_kb

log = logging.getLogger(__name__)

KB_DOCS_DIR = Path(__file__).resolve().parent / "data" / "kb_docs"
EMBED_CACHE_PATH = Path(__file__).resolve().parent / "data" / ".embeddings_cache.json"
OPENROUTER_EMBED_URL = "https://openrouter.ai/api/v1/embeddings"

STOPWORDS = {
    "la", "gi", "cua", "va", "co", "khong", "duoc", "cho", "minh", "toi", "em", "ban",
    "cau", "to", "nhu", "the", "nao", "sao", "thi", "ma", "neu", "khi", "bi", "bi",
    "nhung", "cac", "mot", "nhieu", "it", "rat", "hoi", "nen", "can", "phai", "hay",
    "giup", "voi", "ve", "trong", "ngoai", "tren", "duoi", "sau", "truoc", "de",
    "the", "is", "are", "what", "how", "why", "can", "use", "with", "for", "and", "or",
}

SYNONYM_EXPANSIONS: list[tuple[str, str]] = [
    ("von cuc", "pilling ghet trang silicone"),
    ("ghet trang", "pilling von cuc"),
    ("day mun", "purging breakout kich ung"),
    ("bung mun", "breakout purging kich ung"),
    ("soit ba nhon", "soi ba nhon mun dau den sebaceous filaments"),
    ("soi ba", "soi ba nhon mun dau den"),
    ("mun nam", "malassezia fa-safe nam men"),
    ("da thieu nuoc", "dehydrated tiet dau bu cang rit"),
    ("hut am nguoc", "hyaluronic acid ha am"),
    ("con beo", "cetearyl alcohol cetyl alcohol stearyl alcohol"),
    ("con kho", "alcohol denat ethanol isopropyl"),
    ("dong thoi", "cung luc chung buoi"),
    ("ket hop", "dung chung phoi hop"),
    ("bao lau", "thoi gian hieu qua 28 ngay tuan"),
    ("kcn", "kem chong nang uv"),
    ("srm", "sua rua mat"),
    ("lcl", "lo chan long"),
    ("hang rao", "barrier phuc hoi do rat"),
    ("tham do", "pie gian mao mach"),
    ("tham den", "pih melanin tham mun"),
    ("tham mun", "pih pie mo tham"),
    ("nhu hoa", "dau tay trang sua trang mun an double cleansing"),
    ("dam lai", "kem chong nang kcn thoa lai sunstick makeup"),
    ("2 ngon tay", "luong boi kem chong nang 2mg spf"),
    ("cay mat", "avobenzone oxybenzone kcn vat ly zinc oxide"),
    ("vet trang", "white cast kcn vat ly mang loc"),
    ("seo ro", "seo lom seo loi thu thuat da lieu laser"),
    ("seo loi", "seo ro seo lom thu thuat da lieu"),
    ("mun vo", "hydrocolloid dan mun hocl"),
    ("kem danh rang", "lam tuong fluoride bong hoa chat"),
    ("kem tron", "corticoid ruou thuoc teo da"),
    ("quang tham", "bong mat caffeine vitamin k haloxyl lt18"),
    ("patch test", "quai ham 24 48 gio kich ung"),
    ("retinization", "bong troc lam quen retinol sandwich"),
    ("oxy hoa", "doi mau nau vang vitamin c l-aa"),
]


@dataclass
class KnowledgeChunk:
    doc_id: str
    base_doc_id: str
    doc_type: str
    title: str
    section: str
    tags: list[str]
    text: str               # Contextualized child chunk text for search
    parent_safety: str      # Safety/contraindication block preserved from parent doc
    full_context: str       # Combined parent+child text passed to LLM/UI
    tokens: list[str] = field(default_factory=list)
    ngram_tf: dict[str, float] = field(default_factory=dict)
    ngram_norm: float = 0.0


def _tokenize(text: str) -> list[str]:
    folded = fold_vietnamese(text)
    raw = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", folded)
    out = [t for t in raw if t not in STOPWORDS and len(t) >= 2]
    return out


def _expand_query(query: str) -> str:
    folded = fold_vietnamese(query)
    extras = [exp for cue, exp in SYNONYM_EXPANSIONS if cue in folded]
    return f"{query} {' '.join(extras)}".strip() if extras else query


def _char_ngrams(text: str) -> dict[str, float]:
    folded = re.sub(r"\s+", " ", fold_vietnamese(text)).strip()
    if len(folded) < 3:
        return {}
    counts: Counter[str] = Counter()
    for n in (3, 4):
        for i in range(len(folded) - n + 1):
            g = folded[i : i + n]
            if g.strip():
                counts[g] += 1
    return {k: 1.0 + math.log(v) for k, v in counts.items()}


def _cosine_sparse(a: dict[str, float], norm_a: float, b: dict[str, float], norm_b: float) -> float:
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    dot = sum(val * b[k] for k, val in a.items() if k in b)
    return dot / (norm_a * norm_b)


def _cosine_dense(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na > 0 and nb > 0 else 0.0


def _parse_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) != 3:
        return {}, raw
    meta: dict[str, Any] = {}
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [item.strip() for item in v[1:-1].split(",") if item.strip()]
        else:
            meta[k] = v
    return meta, parts[2].strip()


def _build_chunks(kb: KnowledgeBase) -> list[KnowledgeChunk]:
    chunks: list[KnowledgeChunk] = []

    # 1. Parse all curated Markdown KB docs by ## sections (Parent-Child)
    if KB_DOCS_DIR.exists():
        for path in sorted(KB_DOCS_DIR.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            fm, body = _parse_frontmatter(raw)
            base_id = fm.get("doc_id", path.stem)
            doc_type = fm.get("doc_type", "general")
            title = fm.get("title", path.stem)
            tags = fm.get("tags", [])

            sections: list[tuple[str, str]] = []
            cur_heading = "Tổng quan"
            cur_lines: list[str] = []
            for line in body.splitlines():
                if line.startswith("## "):
                    if cur_lines:
                        sections.append((cur_heading, "\n".join(cur_lines).strip()))
                    cur_heading = line[3:].strip()
                    cur_lines = []
                else:
                    cur_lines.append(line)
            if cur_lines:
                sections.append((cur_heading, "\n".join(cur_lines).strip()))

            # Preserve safety/contraindication section as parent_safety on every sibling child chunk
            safety_blocks = [
                f"## {h}\n{txt}"
                for h, txt in sections
                if any(kw in h.lower() for kw in ("lưu ý", "an toàn", "cảnh báo", "cờ đỏ", "y khoa", "cấm"))
            ]
            parent_safety = "\n".join(safety_blocks).strip()

            for idx, (sec_title, sec_body) in enumerate(sections, 1):
                if not sec_body:
                    continue
                doc_id = f"{base_id}#s{idx}"
                prefix = f"[Nhóm: {doc_type} | Chủ đề: {title} | Mục: {sec_title} | Tags: {', '.join(tags)}]"
                contextual_text = f"{prefix}\n{sec_body}"
                full_ctx = f"### {title} — {sec_title}\n{sec_body}"
                if parent_safety and sec_title not in parent_safety:
                    full_ctx += f"\n\n{parent_safety}"
                ng = _char_ngrams(contextual_text)
                norm = math.sqrt(sum(v * v for v in ng.values()))
                chunks.append(
                    KnowledgeChunk(
                        doc_id=doc_id,
                        base_doc_id=base_id,
                        doc_type=doc_type,
                        title=title,
                        section=sec_title,
                        tags=tags,
                        text=contextual_text,
                        parent_safety=parent_safety,
                        full_context=full_ctx,
                        tokens=_tokenize(contextual_text),
                        ngram_tf=ng,
                        ngram_norm=norm,
                    )
                )

    # 2. Ingest 55 actives table as structured knowledge chunks
    for aid in range(1, 56):
        m = kb.meta[aid]
        top3 = [kb.prob_names[p] for p in range(15) if kb.mat15[(aid, p)] == 3]
        banned = [kb.prob_names[p] for p in range(15) if kb.mat15[(aid, p)] == -1]
        body_lines = [
            f"Hoạt chất: {m['name']} (Nhóm: {m['group']}, Phạm vi: {m['scope']}).",
            f"Vòng độ khỏe & nồng độ: {m['ring_str']}. Chỉ dùng tối: {'Có' if m['pm_only'] else 'Không'}. FA-Safe (mụn nấm): {m['fa_safe']}.",
            f"Phù hợp nhất cho: {', '.join(top3) if top3 else 'Hỗ trợ chăm sóc da'}.",
        ]
        if banned and m["scope"] == "OTC":
            body_lines.append(f"Cấm / nên tránh khi đang gặp: {', '.join(banned)}.")
        if m["note"]:
            body_lines.append(f"Lưu ý lâm sàng: {m['note']}")
        text_body = "\n".join(body_lines)
        doc_id = f"ACT-{aid:02d}"
        prefix = f"[Nhóm: actives_and_layering | Hoạt chất: {m['name']}]"
        ctx = f"{prefix}\n{text_body}"
        ng = _char_ngrams(ctx)
        chunks.append(
            KnowledgeChunk(
                doc_id=doc_id,
                base_doc_id=doc_id,
                doc_type="actives_and_layering",
                title=m["name"],
                section="Hồ sơ hoạt chất",
                tags=[m["group"], m["mech"].lower()],
                text=ctx,
                parent_safety=m["note"],
                full_context=text_body,
                tokens=_tokenize(ctx),
                ngram_tf=ng,
                ngram_norm=math.sqrt(sum(v * v for v in ng.values())),
            )
        )

    return chunks


class HybridRagStore:
    """In-memory BM25 + Char-Ngram + Optional OpenRouter Dense Embeddings with RRF fusion."""

    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self.chunks = _build_chunks(kb)
        self.N = len(self.chunks)
        self.avgdl = sum(len(c.tokens) for c in self.chunks) / max(1, self.N)
        df: Counter[str] = Counter()
        self.tf_per_doc: list[Counter[str]] = []
        for c in self.chunks:
            cnt = Counter(c.tokens)
            self.tf_per_doc.append(cnt)
            for term in cnt:
                df[term] += 1
        self.idf = {
            term: math.log(1.0 + (self.N - freq + 0.5) / (freq + 0.5))
            for term, freq in df.items()
        }
        self._dense_vectors: list[list[float]] | None = None
        self._dense_hash: str | None = None

    def _corpus_fingerprint(self) -> str:
        h = hashlib.sha256()
        h.update(settings.ai_embedding_model.encode("utf-8"))
        for c in self.chunks:
            h.update(c.doc_id.encode("utf-8"))
            h.update(c.text.encode("utf-8"))
        return h.hexdigest()[:20]

    def _fetch_embeddings(self, texts: list[str], client: httpx.Client | None = None) -> list[list[float]] | None:
        if not settings.openrouter_api_key or not settings.ai_embedding_model:
            return None
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "HTTP-Referer": settings.frontend_url,
            "X-Title": "SkinRoutine AI Embeddings",
        }
        http = client or httpx.Client(timeout=20.0)
        try:
            vectors: list[list[float]] = []
            # Batch 32 texts per call to respect payload limits cleanly
            for i in range(0, len(texts), 32):
                batch = texts[i : i + 32]
                resp = http.post(
                    OPENROUTER_EMBED_URL,
                    json={"model": settings.ai_embedding_model, "input": batch, "encoding_format": "float"},
                    headers=headers,
                    timeout=20.0,
                )
                if resp.status_code != 200:
                    log.warning("OpenRouter embeddings returned HTTP %s", resp.status_code)
                    return None
                data = resp.json().get("data", [])
                if len(data) != len(batch):
                    return None
                data_sorted = sorted(data, key=lambda x: x.get("index", 0))
                vectors.extend(item["embedding"] for item in data_sorted)
            return vectors
        except Exception as exc:
            log.warning("OpenRouter embeddings unavailable, falling back to sparse RRF: %s", exc)
            return None
        finally:
            if client is None:
                http.close()

    def _ensure_dense_index(self, client: httpx.Client | None = None) -> list[list[float]] | None:
        if not settings.openrouter_api_key or not settings.ai_embedding_model:
            return None
        fp = self._corpus_fingerprint()
        if self._dense_vectors is not None and self._dense_hash == fp:
            return self._dense_vectors

        if EMBED_CACHE_PATH.exists():
            try:
                cached = json.loads(EMBED_CACHE_PATH.read_text(encoding="utf-8"))
                if cached.get("fingerprint") == fp and len(cached.get("vectors", [])) == self.N:
                    self._dense_vectors = cached["vectors"]
                    self._dense_hash = fp
                    return self._dense_vectors
            except Exception:
                pass

        vectors = self._fetch_embeddings([c.text for c in self.chunks], client=client)
        if vectors and len(vectors) == self.N:
            self._dense_vectors = vectors
            self._dense_hash = fp
            try:
                EMBED_CACHE_PATH.write_text(
                    json.dumps({"fingerprint": fp, "model": settings.ai_embedding_model, "vectors": vectors}),
                    encoding="utf-8",
                )
            except Exception as exc:
                log.warning("Could not write embedding cache: %s", exc)
            return self._dense_vectors
        return None

    def _bm25_scores(self, query_tokens: list[str]) -> list[float]:
        k1, b = 1.5, 0.75
        scores = [0.0] * self.N
        if not query_tokens:
            return scores
        for idx, c in enumerate(self.chunks):
            dl = len(c.tokens) or 1
            tf_doc = self.tf_per_doc[idx]
            s = 0.0
            for qt in query_tokens:
                tf = tf_doc.get(qt, 0)
                if tf == 0:
                    continue
                idf = self.idf.get(qt, 0.0)
                denom = tf + k1 * (1.0 - b + b * dl / self.avgdl)
                s += idf * (tf * (k1 + 1.0)) / denom
            scores[idx] = s
        return scores

    def search(
        self,
        query: str,
        *,
        top_k: int = 4,
        doc_types: set[str] | None = None,
        use_dense: bool = True,
        client: httpx.Client | None = None,
    ) -> dict[str, Any]:
        """Hybrid search combining BM25 + Char-Ngram + (optional) Dense Embeddings via RRF."""
        expanded = _expand_query(query)
        q_tokens = _tokenize(expanded)
        raw_q_tokens = set(_tokenize(query))

        bm25 = self._bm25_scores(q_tokens)
        q_ng = _char_ngrams(expanded)
        q_ng_norm = math.sqrt(sum(v * v for v in q_ng.values()))
        ngram_sims = [_cosine_sparse(q_ng, q_ng_norm, c.ngram_tf, c.ngram_norm) for c in self.chunks]

        dense_sims: list[float] | None = None
        if use_dense and settings.openrouter_api_key and settings.ai_embedding_model:
            corpus_vecs = self._ensure_dense_index(client=client)
            if corpus_vecs is not None:
                q_vecs = self._fetch_embeddings([query], client=client)
                if q_vecs and len(q_vecs) == 1:
                    qv = q_vecs[0]
                    dense_sims = [_cosine_dense(qv, dv) for dv in corpus_vecs]

        # Build ranks for RRF fusion (restrict to doc_types if filtered, while preserving full-index BM25 IDF)
        candidate_indices = [
            i for i, c in enumerate(self.chunks) if (not doc_types or c.doc_type in doc_types)
        ]
        bm25_ranked = sorted(candidate_indices, key=lambda i: bm25[i], reverse=True)
        ng_ranked = sorted(candidate_indices, key=lambda i: ngram_sims[i], reverse=True)

        rrf_scores: dict[int, float] = {i: 0.0 for i in candidate_indices}
        for rank, idx in enumerate(bm25_ranked[:25]):
            if bm25[idx] > 0:
                rrf_scores[idx] += 1.6 / (rank + 60)
        for rank, idx in enumerate(ng_ranked[:25]):
            if ngram_sims[idx] > 0.05:
                rrf_scores[idx] += 0.5 / (rank + 60)

        if dense_sims is not None:
            dense_ranked = sorted(candidate_indices, key=lambda i: dense_sims[i], reverse=True)
            for rank, idx in enumerate(dense_ranked[:25]):
                if dense_sims[idx] > 0.25:
                    rrf_scores[idx] += 1.4 / (rank + 60)

        # Light tie-breaker for curated playbooks & tag/title matches (never overrides strong BM25 rank #1)
        for idx in candidate_indices:
            c = self.chunks[idx]
            if c.doc_type != "actives_and_layering" and bm25[idx] >= 2.0:
                rrf_scores[idx] += 0.0022
            tag_tokens = set(_tokenize(" ".join(c.tags) + " " + c.title))
            overlap = len(raw_q_tokens & tag_tokens)
            if overlap > 0 and bm25[idx] > 0:
                rrf_scores[idx] += min(0.004, 0.0012 * overlap)

        final_ranked = sorted(candidate_indices, key=lambda i: rrf_scores[i], reverse=True)
        best_bm25 = max((bm25[i] for i in candidate_indices), default=0.0)
        best_ng = max((ngram_sims[i] for i in candidate_indices), default=0.0)
        best_dense = max((dense_sims[i] for i in candidate_indices), default=0.0) if dense_sims is not None else 0.0

        # Domain vocabulary + multi-word skincare phrase check prevents false hits on non-skincare queries
        folded_q = fold_vietnamese(query)
        domain_tokens = {
            "skincare", "routine", "retinol", "retinal", "tretinoin", "adapalene", "bakuchiol",
            "hyaluronic", "niacinamide", "ceramide", "salicylic", "glycolic", "mandelic", "lactic",
            "azelaic", "tranexamic", "arbutin", "thiamidol", "melasyl", "cetearyl", "cetyl",
            "avobenzone", "octinoxate", "oxybenzone", "methylisothiazolinone", "mci", "purging",
            "breakout", "pilling", "malassezia", "fa-safe", "maskne", "spicule", "hocl", "bpo",
            "sulfur", "bha", "aha", "pha", "lha", "kcn", "srm", "lcl", "spf", "inci", "pie",
            "pih", "peel", "peptide", "panthenol", "ectoin", "pdrn", "exosome", "galactomyces",
            "bifida", "collagen", "squalane", "urea", "zinc", "cica", "serum", "toner",
            "moisturizer", "sunscreen", "cleanser", "parfum", "fragrance", "alcohol", "salicylate",
            "sandwich", "cycling", "eyecream", "lip", "retinoic", "ghk-cu", "l-aa", "vitamin",
            "ppd", "uva", "uvb", "hev", "tinosorb", "uvinul", "mexoryl", "triasorb", "sunstick",
            "retinization", "corticoid", "fluoride", "aloin", "haloxyl", "caffeine", "hydrocolloid",
            "micellar", "surfactant", "sls", "sles", "glucoside", "comedogenic", "non-comedogenic",
        }
        domain_phrases = [
            "da dau", "da kho", "da hon hop", "da nhay cam", "da thieu nuoc", "hang rao",
            "mun an", "mun viem", "mun nam", "mun dau den", "mun boc", "mun nang", "len mun", "bi mun",
            "tham do", "tham den", "tham mun", "nam nong", "nam mang", "tan nhang", "xin mau",
            "soi ba nhon", "lo chan long", "day mun", "bung mun", "von cuc", "ghet trang",
            "kem chong nang", "kem duong", "sua rua mat", "tay trang", "te bao chet",
            "hoat chat", "my pham", "kich ung", "di ung", "hut am nguoc", "con kho", "con beo",
            "dieu hoa", "tap gym", "khau trang", "duong am", "duong sang", "lao hoa", "cang bong",
            "rua mat", "thieu nuoc", "tiet dau", "nhu hoa", "dam lai", "2 ngon tay", "cay mat",
            "vet trang", "seo ro", "seo loi", "mun vo", "nan mun", "lot mun", "tam giac nguy hiem",
            "kem danh rang", "nuoc vo gao", "kem tron", "ruou thuoc", "baking soda", "chuom da",
            "quang tham", "bong mat", "vung mat", "vung co", "duong moi", "day thi", "nam gioi",
            "patch test", "short contact", "short-contact", "double cleansing", "lam sach",
            "nong do", "oxy hoa", "doi mau",
        ]
        has_domain_evidence = bool(raw_q_tokens & domain_tokens) or any(p in folded_q for p in domain_phrases)
        sufficient = (
            (best_dense >= 0.55)
            or (has_domain_evidence and (best_bm25 >= 5.0 or best_ng >= 0.20))
            or (best_bm25 >= 18.0 and best_ng >= 0.24)
        )

        hits = []
        if sufficient:
            act_count = 0
            doc_counts: Counter[str] = Counter()
            for idx in final_ranked:
                if len(hits) >= top_k:
                    break
                if bm25[idx] <= 0 and ngram_sims[idx] < 0.14 and (dense_sims is None or dense_sims[idx] < 0.45):
                    continue
                c = self.chunks[idx]
                if c.base_doc_id.startswith("ACT-"):
                    if act_count >= 2:
                        continue
                    act_count += 1
                else:
                    # Per-document diversity cap: max 2 sections from the same KB doc in top_k
                    if doc_counts[c.base_doc_id] >= 2:
                        continue
                    doc_counts[c.base_doc_id] += 1
                hits.append(
                    {
                        "doc_id": c.doc_id,
                        "base_doc_id": c.base_doc_id,
                        "doc_type": c.doc_type,
                        "title": c.title,
                        "section": c.section,
                        "content": c.full_context,
                        "rrf_score": round(rrf_scores[idx], 5),
                        "bm25": round(bm25[idx], 3),
                    }
                )

        return {
            "sufficient_evidence": sufficient and len(hits) > 0,
            "dense_used": dense_sims is not None,
            "best_bm25": round(best_bm25, 3),
            "best_ngram": round(best_ng, 3),
            "hits": hits,
        }


@functools.lru_cache(maxsize=1)
def get_rag_store() -> HybridRagStore:
    return HybridRagStore(load_kb())
