"""Hybrid RAG Knowledge Store (Parent-Child Markdown Chunking + BM25 + Char-Ngram + OpenRouter Embeddings + RRF).

Follows the 7-layer RAG architecture:
  1. Ingestion: Markdown KB docs (kb_docs/*.md) + 55-active reference table.
  2. Parent-Child Chunking: Section-level child chunks with Contextual Prefix
     plus parent safety summary preservation so contraindications are never dropped.
  3. Sparse Retrieval: Accent-folded BM25 + char 3-4-gram TF-IDF (works offline).
  4. Dense Retrieval: OpenRouter /api/v1/embeddings with sha256 drift-checked cache
     (gracefully optional when OPENROUTER_API_KEY is unset).
  5. Fusion & Rerank: Reciprocal Rank Fusion (k=10) + metadata boost + optional LLM rerank.
  6. Grounding & Refusal: Relevance threshold detects out-of-corpus queries to prevent hallucination.
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import math
import re
import threading
import time
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from ..config import settings
from ..scoring.kb import fold_vietnamese
from .active_kb import KnowledgeBase, load_kb

log = logging.getLogger(__name__)

KB_DOCS_DIR = Path(__file__).resolve().parent / "data" / "kb_docs"
# Everyday questions each section answers: {doc_id: {part of the section heading: [question, ...]}}.
SECTION_QUESTIONS_PATH = Path(__file__).resolve().parent / "data" / "section_questions.json"
EMBED_CACHE_PATH = Path(__file__).resolve().parent / "data" / ".embeddings_cache.json"
OPENROUTER_EMBED_URL = "https://openrouter.ai/api/v1/embeddings"
# Reciprocal Rank Fusion constant. The usual 60 suits lists of thousands; over this ~85-chunk
# corpus it flattened a clear BM25 lead into a near tie (measured with tests/eval_rag_52.py).
RRF_K = 10
# After an embeddings call fails, answer from sparse retrieval only for this long before retrying.
DENSE_RETRY_AFTER_S = 600.0

STOPWORDS = {
    "la", "gi", "cua", "va", "co", "khong", "duoc", "cho", "minh", "toi", "em", "ban",
    "cau", "to", "nhu", "the", "nao", "sao", "thi", "ma", "neu", "khi", "bi", "bi",
    "nhung", "cac", "mot", "nhieu", "it", "rat", "hoi", "nen", "can", "phai", "hay",
    "giup", "voi", "ve", "trong", "ngoai", "tren", "duoi", "sau", "truoc", "de",
    "the", "is", "are", "what", "how", "why", "can", "use", "with", "for", "and", "or",
    # English function words: they carry no meaning against a Vietnamese corpus.
    "a", "an", "of", "in", "on", "be", "do", "does", "did", "my", "me", "you", "your",
    "this", "that", "these", "those", "should", "would", "could", "need", "get", "when", "which",
    "who", "there", "under", "until", "into", "about", "vs", "if", "so", "any", "some",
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
    # Not plain "bao lâu": it also asks how often to reapply or how long a jar keeps.
    ("thay hieu qua", "thoi gian hieu qua 28 ngay tuan moc ky vong"),
    ("moi thay", "thoi gian hieu qua 28 ngay tuan moc ky vong"),
    ("boi lai", "dam lai thoa lai kem chong nang"),
    ("thoa lai", "dam lai kem chong nang"),
    ("de duoc bao lau", "han su dung pao bao quan"),
    ("test di ung", "patch test cach thu truoc khi boi toan mat"),
    ("uong sua", "sua bo che do an do ngot loi song"),
    ("tay trang xong", "double cleansing lam sach kep"),
    ("thu san pham moi", "patch test cach thu truoc khi boi toan mat"),
    ("do dau", "da dau tiet dau kiem dau"),
    ("do rat", "hang rao barrier cap cuu phuc hoi"),
    ("kcn", "kem chong nang uv"),
    ("srm", "sua rua mat"),
    ("lcl", "lo chan long"),
    ("hang rao", "barrier phuc hoi do rat"),
    ("tham do", "pie gian mao mach"),
    ("tham den", "pih melanin tham mun"),
    ("tham mun", "pih pie mo tham"),
    # Everyday Vietnamese paraphrases of the terms the documents use.
    ("may lanh", "dieu hoa"),
    ("phong lanh", "dieu hoa"),
    ("thoa", "boi"),
    ("chong nang", "kem chong nang kcn"),
    ("lot da", "peel acid tay da chet"),
    ("rat do", "do rat"),
    ("mong do", "do rat hang rao barrier phuc hoi"),
    ("thay xot", "do rat cham chich hang rao barrier phuc hoi"),
    ("vun", "von cuc pilling"),
    ("danh nen", "trang diem cushion lop nen"),
    ("thu tu", "thu tu layering tang"),
    ("cac buoc", "thu tu layering tang"),
    ("truoc hay sau", "thu tu layering tang"),
    ("nan mun", "mun mu vua vo xu ly seo vung tam giac nguy hiem"),
    ("dau mui", "mun dau den soi ba nhon"),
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
    ("patch test", "cach patch test thu truoc khi boi toan mat"),
    ("retinization", "bong troc lam quen retinol sandwich"),
    ("oxy hoa", "doi mau nau vang vitamin c l-aa"),
    ("sau laser", "sau thu thuat clinic phuc hoi peel lan kim post-procedure"),
    ("sau peel", "sau thu thuat clinic phuc hoi laser lan kim post-procedure"),
    ("lan kim", "sau thu thuat clinic phuc hoi microneedling laser peel post-procedure"),
    ("han su dung", "pao expiration exp bao quan bien chat oxy hoa"),
    ("het han", "han su dung pao expiration exp bao quan bien chat"),
    ("qua han", "han su dung pao expiration exp bao quan bien chat"),
    ("mo nap", "pao han su dung expiration exp bao quan bien chat"),
    ("mui la", "bien chat oxy hoa han su dung pao bao quan"),
    ("vung da moi", "duong moi tham moi moi kho lip care lips spf"),
    ("moi bi kho", "duong moi tham moi moi kho nut ne moi lip care lips"),
    ("sam den", "sam da xin mau tang sac to pih melanin duong sang brightening dullness"),
    ("sam da", "xin mau tang sac to pih melanin duong sang brightening dullness"),
    ("den sam", "sam da xin mau tang sac to pih melanin duong sang brightening dullness"),
    ("chay nang", "sam da tang sac to tia uv photoaging duong sang phuc hoi"),
    ("sang lai", "duong sang lam sang bat tone brightening vitamin c niacinamide pih"),
    ("lam sang", "duong sang bat tone brightening vitamin c niacinamide arbutin"),
    ("deu mau", "xin mau tang sac to brightening duong sang dullness"),
    ("tham moi", "duong moi son duong lip care lips spf chong nang moi"),
    ("moi tham", "duong moi son duong lip care lips spf chong nang moi"),
    ("moi kho", "duong moi nut ne moi lip care lips son duong"),
    ("nut ne moi", "duong moi moi kho lip care lips son duong"),
    ("noi tiet", "mun noi tiet hormone mun an mun viem cam"),
    ("mun lung", "mun co the sua tam bha bpo viem nang long"),
    ("da ga", "day sung nang long keratosis pilaris kp urea lactic"),
    ("moc nen", "cakey kho bong cap am ha nmf"),
    ("xuong tong", "oxy hoa dau thua chong oxy hoa"),
    ("whey", "dinh duong sua bo igf-1 mun"),
    ("thuc khuya", "stress cortisol ngu mun"),
    ("he vi sinh", "microbiome acid mantle ph da"),
    ("may led", "den led anh sang do xanh thiet bi"),
    ("den led", "may led anh sang do xanh thiet bi"),
    ("dien di", "may day tinh chat thiet bi"),
    ("slugging", "vaseline petrolatum khoa am"),
    ("vaseline", "slugging petrolatum khoa am"),
    ("xit khoang", "face mist cap am"),
    ("mat na giay", "sheet mask tinh chat"),
    ("mat na ngu", "sleeping mask khoa am"),
    ("mat na dat set", "clay mask kiem dau"),
]

# The documents are Vietnamese. Without dense embeddings an English question shares almost no
# words with them, so English skincare terms are bridged to the Vietnamese ones the documents use.
EN_BRIDGE: list[tuple[str, str]] = [
    ("sunscreen", "kem chong nang kcn spf"),
    ("sunblock", "kem chong nang kcn spf"),
    ("pill", "von cuc pilling ghet trang"),
    ("pilling", "von cuc pilling ghet trang"),
    ("makeup", "trang diem cushion"),
    ("foundation", "trang diem cushion lop nen"),
    ("barrier", "hang rao barrier"),
    ("repair", "phuc hoi"),
    ("damaged", "ton thuong vo"),
    ("indoors", "o nha dieu hoa van phong"),
    ("indoor", "o nha dieu hoa van phong"),
    ("office", "dieu hoa van phong"),
    ("air conditioning", "dieu hoa"),
    ("dehydrated", "thieu nuoc dehydrated"),
    ("dehydration", "thieu nuoc dehydrated"),
    ("oily", "da dau"),
    ("dry skin", "da kho"),
    ("skin type", "loai da"),
    ("order", "thu tu layering tang"),
    ("apply", "thu tu boi"),
    ("layering", "thu tu layering tang"),
    ("before or after", "thu tu layering tang"),
    ("how long", "bao lau thoi gian"),
    ("reapply", "dam lai thoa lai boi lai"),
    ("how often", "bao lau tan suat"),
    ("works", "hieu qua"),
    ("results", "hieu qua"),
    ("fungal acne", "mun nam malassezia fa-safe"),
    ("blackheads", "mun dau den"),
    ("blackhead", "mun dau den"),
    ("sebaceous filaments", "soi ba nhon"),
    ("acne marks", "tham mun pih pie"),
    ("dark spots", "tham den pih"),
    ("red marks", "tham do pie"),
    ("melasma", "nam nong"),
    ("purging", "purging day mun"),
    ("breakout", "breakout bung mun"),
    ("irritation", "kich ung"),
    ("sensitive", "nhay cam"),
    ("mask", "khau trang maskne"),
    ("gym", "tap gym"),
    ("workout", "tap gym"),
    ("sweat", "mo hoi tap gym"),
    ("hot water", "nuoc nong"),
    ("dairy", "sua bo"),
    ("sugar", "do ngot"),
    ("diet", "che do an"),
    ("fragrance", "huong lieu"),
    ("alcohol", "con"),
    ("moisturizer", "kem duong"),
    ("texture", "ket cau"),
    ("humid", "nong am"),
    ("difference", "phan biet"),
    ("treat", "tri"),
    ("acne", "mun"),
    ("back acne", "mun lung mun co the sua tam bha"),
    ("keratosis pilaris", "day sung nang long da ga kp urea lactic"),
    ("post laser", "sau laser sau thu thuat phuc hoi"),
    ("shelf life", "han su dung pao expiration exp bao quan"),
    ("expiration", "han su dung pao expiration exp bao quan"),
    ("expired", "het han han su dung pao expiration exp bao quan"),
    ("expire", "het han han su dung pao expiration exp bao quan"),
    ("exfoliate", "tay te bao chet tay da chet exfoliation exfoliating exfoliant aha bha pha frequency"),
    ("exfoliating", "tay te bao chet tay da chet exfoliation exfoliant aha bha pha frequency"),
    ("exfoliation", "tay te bao chet tay da chet exfoliating exfoliant aha bha pha frequency"),
    ("exfoliant", "tay te bao chet tay da chet exfoliation exfoliating aha bha pha"),
    ("cleanser", "sua rua mat srm lam sach cleansing"),
    ("face wash", "sua rua mat srm lam sach cleanser"),
    ("hyperpigmentation", "tang sac to tham den pih melanin duong sang brightening"),
    ("uneven skin tone", "khong deu mau xin mau sam da brightening dullness"),
    ("dullness", "xin mau sam da brightening duong sang"),
    ("dull skin", "xin mau sam da brightening duong sang"),
    ("sunburn", "chay nang phuc hoi hang rao barrier"),
    ("hormonal acne", "mun noi tiet mun an mun viem cam"),
    ("closed comedones", "mun an mun dau trang comedones"),
    ("whiteheads", "mun an mun dau trang comedones"),
    ("pores", "lo chan long lcl"),
    ("wrinkles", "nep nhan lao hoa aging"),
    ("fine lines", "nep nhan lao hoa aging"),
    ("anti-aging", "chong lao hoa nep nhan retinol peptide"),
    ("redness", "do rat ung do kich ung hang rao"),
    ("stinging", "cham chich do rat kich ung hang rao"),
    ("flaking", "bong troc kho bong hang rao"),
    ("tightness", "kho cang thieu nuoc hang rao"),
    ("moisture barrier", "hang rao bao ve da barrier lipid ceramide"),
    ("skin barrier", "hang rao bao ve da barrier lipid ceramide"),
    ("dark lips", "tham moi duong moi lip care lips spf"),
    ("chapped lips", "moi kho nut ne moi duong moi lip care lips"),
    ("dry lips", "moi kho nut ne moi duong moi lip care lips"),
    ("lip balm", "son duong duong moi lip care lips spf"),
    ("lip care", "duong moi cham soc moi son duong lips"),
    ("photoaging", "lao hoa photoaging uva collagen"),
    ("microbiome", "he vi sinh microbiome acid mantle"),
    ("double cleanse", "double cleansing nhu hoa dau tay trang"),
    ("emulsify", "nhu hoa dau tay trang"),
    ("patch test", "cach patch test thu truoc khi boi toan mat"),
    ("dark circles", "quang tham bong mat caffeine vitamin k"),
    ("acne scars", "seo ro seo loi thu thuat da lieu"),
    ("slugging", "slugging vaseline petrolatum khoa am"),
    ("facial oil", "dau duong facial oil"),
    ("make up", "makeup trang diem skincare"),
    ("routien", "routine skincare"),
    ("rountine", "routine skincare"),
    ("ruotine", "routine skincare"),
    ("skincrae", "skincare"),
    ("face mist", "xit khoang face mist"),
    ("sheet mask", "mat na giay sheet mask"),
    ("sleeping mask", "mat na ngu sleeping mask"),
    ("clay mask", "mat na dat set clay mask"),
    ("led mask", "den led may led anh sang"),
]

# Skincare vocabulary for the out-of-corpus gate. HybridRagStore adds every document tag, every
# active's name and alias, and every English bridge cue to this list, so new documents widen it.
DOMAIN_TERMS: set[str] = {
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
            "slugging", "vaseline", "petrolatum", "microdart", "sunstick", "cushion", "emulsion",
            "led", "facial oil", "face mist", "sheet mask", "sleeping mask", "clay mask",
}
DOMAIN_PHRASES: list[str] = [
            "da dau", "da kho", "da hon hop", "da nhay cam", "da thieu nuoc", "hang rao",
            "mun an", "mun viem", "mun nam", "mun dau den", "mun boc", "mun nang", "len mun", "bi mun",
            "tham do", "tham den", "tham mun", "nam nong", "nam mang", "tan nhang", "xin mau",
            "sam da", "sam den", "den sam", "chay nang", "sang da", "lam sang", "khong deu mau",
            "tham moi", "moi tham", "moi kho", "nut ne moi", "duong moi", "son duong", "cham soc moi", "tay da chet moi",
            "dark lips", "chapped lips", "dry lips", "lip care", "lip balm",
            "soi ba nhon", "lo chan long", "day mun", "bung mun", "von cuc", "ghet trang",
            "kem chong nang", "kem duong", "sua rua mat", "tay trang", "te bao chet",
            "hoat chat", "my pham", "kich ung", "di ung", "hut am nguoc", "con kho", "con beo",
            "dieu hoa", "tap gym", "khau trang", "duong am", "duong sang", "lao hoa", "cang bong",
            "rua mat", "thieu nuoc", "tiet dau",
            "mat na ngu", "mat na giay", "mat na dat set", "dau duong", "may rua mat",
            "den led", "may led", "dien di", "xit khoang", "cham mun", "mieng dan mun",
            "do hai ben ma", "do ma", "hay bi do", "ung do",
    "skin", "skincare", "duong da", "cham soc da", "chong nang", "trang diem", "lot da", "dep da",
    "mun",
    "do dau nhieu", "bong dau", "da mat",
    # Shiny, greasy skin ('đổ dầu bóng loáng'); 'đổ dầu' alone also folds from 'đỏ đau'.
    "dau bong", "bong loang", "bong nhon", "da bong", "nhon rit", "dau nhon",
]
# Tags, aliases and bridge cues that are ordinary words outside skincare ('nam' is also 'năm',
# 'kem' is also ice cream), so they must not count as evidence on their own.
GENERIC_TERMS: set[str] = {
    "nam", "kem", "order", "apply", "results", "works", "difference", "diet", "sugar", "office",
    "repair", "damaged", "o nha", "mask", "humid", "nong am", "hieu qua", "bao lau", "thoi gian",
    "ket hop", "dong thoi", "treat", "cac buoc", "thoa", "vun", "danh nen", "phong lanh",
    "may lanh", "dau mui", "thu tu", "moi dung", "onboarding", "lanh kho", "thoi tiet", "hot water",
    "makeup", "foundation", "gym", "workout", "sweat", "indoor", "indoors", "alcohol", "dairy",
    "sua bo", "do ngot", "thuc khuya", "how often", "do dau", "mo nap", "de duoc bao lau", "uong sua", "texture", "ket cau", "che do an", "enzyme", "caffeine", "clay",
    "glycerin", "collagen", "dieu hoa", "khau trang", "tap gym", "rat do", "lip",
}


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
    questions: list[str] = field(default_factory=list)  # search only, never shown
    source_id: str = ""
    source_url: str = ""


def _tokenize(text: str) -> list[str]:
    """Accent-folded tokens, plus the accented form when it differs.

    Folding lets people type without accents, but it merges words such as 'nám' (melasma) and
    'nấm' (fungus) into 'nam'. Keeping the accented form as an extra token lets a query typed with
    accents prefer the right one, while an unaccented query still matches the folded form.
    """
    out: list[str] = []
    for word in re.findall(r"[^\W_]+(?:-[^\W_]+)*", text.lower()):
        folded = fold_vietnamese(word)
        if folded in STOPWORDS or len(folded) < 2 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", folded):
            continue
        out.append(folded)
        if word != folded:
            out.append(word)
    return out


# Word pairs that appear in any kind of question, so they say nothing about the topic.
QUESTION_FILLER = {
    "lam_sao", "lam_gi", "phai_lam", "the_nao", "duoc_khong", "co_khong", "bao_lau", "bao_nhieu",
    "khi_nao", "co_sao", "sao_khong", "co_tot", "tot_khong", "co_hai", "hai_khong", "co_can",
    "can_khong", "co_nen", "co_phai", "phai_khong", "la_gi", "la_sao", "thi_sao", "thi_lam",
    "nhu_the", "duoc_bao", "de_duoc", "lau_thi", "xong_co",
    "da_bi", "boi_kem", "co_bi", "bi_mun", "dung_kem", "tri_tham", "nen_lam", "lam_duoc", "bi_noi",
}


def _phrases(text: str) -> list[str]:
    """Adjacent syllable pairs ('nan_mun', 'boi_lai'). Most Vietnamese words have two syllables,
    and one syllable alone ('lại', 'mở', 'bao') matches almost anything."""
    words = re.findall(r"[a-z0-9]+", fold_vietnamese(text))
    return [f"{a}_{b}" for a, b in zip(words, words[1:]) if not (a in STOPWORDS and b in STOPWORDS)]


class _Bm25:
    """BM25 over one field of the chunks."""

    def __init__(self, docs: list[list[str]]):
        self.tf = [Counter(d) for d in docs]
        self.lengths = [len(d) or 1 for d in docs]
        self.avgdl = sum(self.lengths) / max(1, len(docs))
        df: Counter[str] = Counter(term for tf in self.tf for term in tf)
        self.idf = {t: math.log(1.0 + (len(docs) - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query_tokens: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
        out = [0.0] * len(self.tf)
        for i, tf_doc in enumerate(self.tf):
            norm = k1 * (1.0 - b + b * self.lengths[i] / self.avgdl)
            for qt in query_tokens:
                tf = tf_doc.get(qt, 0)
                if tf:
                    out[i] += self.idf[qt] * (tf * (k1 + 1.0)) / (tf + norm)
        return out


# The document-type filter is a guess from a few keywords. It is only used when its best section
# scores at least this share of the best section overall.
FILTER_MIN_SHARE = 0.75
# How much matching one of a section's everyday questions adds.
QUESTION_WEIGHT = 0.5


# The catch-all "notes and red flags" section of a document mentions a bit of everything, so it
# only leads when the question is about safety. (Its text is still attached to its siblings.)
SAFETY_HEADINGS = ("lưu ý an toàn", "safety notes", "medical red flags")
SAFETY_CUES = ("an toan", "luu y", "nguy hiem", "bac si", "co do", "co hai", "tac dung phu", "canh bao", "di kham")
SAFETY_WEIGHT = 0.5
# How much a match in the section heading, and a two-syllable match, add to the plain BM25 score.
# Chosen by measuring: larger values let a heading outrank the section that really answers.
HEADING_WEIGHT = 0.15
PHRASE_WEIGHT = 0.5


def _cue_in(cue: str, folded: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(cue) + r"(?![a-z0-9])", folded) is not None


def _expand_query(query: str) -> str:
    """Append synonym / bridge terms the query does not already contain. Repeating words the
    person typed would double their weight and pull answers toward them."""
    folded = fold_vietnamese(query)
    present = set(folded.split())
    extras: list[str] = []
    for cue, exp in [*SYNONYM_EXPANSIONS, *EN_BRIDGE]:
        if _cue_in(cue, folded):
            for word in exp.split():
                if word not in present:
                    present.add(word)
                    extras.append(word)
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


def load_section_questions() -> dict[str, dict[str, list[str]]]:
    if not SECTION_QUESTIONS_PATH.exists():
        return {}
    data = json.loads(SECTION_QUESTIONS_PATH.read_text(encoding="utf-8"))
    return {doc_id: sections for doc_id, sections in data.items() if not doc_id.startswith("_")}


def _build_chunks(kb: KnowledgeBase) -> list[KnowledgeChunk]:
    chunks: list[KnowledgeChunk] = []
    section_questions = load_section_questions()

    # 1. Parse all curated Markdown KB docs by ## sections (Parent-Child)
    if KB_DOCS_DIR.exists():
        for path in sorted(KB_DOCS_DIR.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            fm, body = _parse_frontmatter(raw)
            base_id = fm.get("doc_id", path.stem)
            doc_type = fm.get("doc_type", "general")
            title = fm.get("title", path.stem)
            tags = fm.get("tags", [])
            source_id = str(fm.get("source_id", "") or "")
            source_url = str(fm.get("source_url", "") or "")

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
            def _is_safety_heading(h: str) -> bool:
                hl = h.lower()
                return any(
                    kw in hl
                    for kw in (
                        "lưu ý", "an toàn", "cảnh báo", "cờ đỏ", "y khoa", "cấm",
                        "safety", "red flag", "warning", "contraindication", "medical",
                    )
                )

            safety_blocks = [
                f"## {h}\n{txt}"
                for h, txt in sections
                if _is_safety_heading(h)
            ]
            parent_safety = "\n".join(safety_blocks).strip()

            for idx, (sec_title, sec_body) in enumerate(sections, 1):
                if not sec_body:
                    continue
                doc_id = f"{base_id}#s{idx}"
                prefix = f"[Nhóm: {doc_type} | Chủ đề: {title} | Mục: {sec_title} | Tags: {', '.join(tags)}]"
                contextual_text = f"{prefix}\n{sec_body}"
                full_ctx = f"### {title} — {sec_title}\n{sec_body}"
                if parent_safety and not _is_safety_heading(sec_title):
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
                        questions=[
                            q
                            for heading_part, qs in section_questions.get(base_id, {}).items()
                            if heading_part.lower() in sec_title.lower()
                            for q in qs
                        ],
                        source_id=source_id,
                        source_url=source_url,
                    )
                )

    # 2. Ingest 55 actives table as structured knowledge chunks
    from .knowledge import public_fa_safe, public_note, public_ring

    for aid in range(1, 56):
        m = kb.meta[aid]
        top3 = [kb.prob_names[p] for p in range(15) if kb.mat15[(aid, p)] == 3]
        banned = [kb.prob_names[p] for p in range(15) if kb.mat15[(aid, p)] == -1]
        body_lines = [
            f"Hoạt chất: {m['name']} (Nhóm: {m['group']}, Phạm vi: {m['scope']}).",
            f"Mức độ & nồng độ: {public_ring(m['ring_str'])}. Chỉ dùng tối: {'Có' if m['pm_only'] else 'Không'}. Mụn nấm: {public_fa_safe(m['fa_safe'])}.",
            f"Phù hợp nhất cho: {', '.join(top3) if top3 else 'Hỗ trợ chăm sóc da'}.",
        ]
        if banned and m["scope"] == "OTC":
            body_lines.append(f"Cấm / nên tránh khi đang gặp: {', '.join(banned)}.")
        if m["note"]:
            body_lines.append(f"Lưu ý lâm sàng: {public_note(aid, m['note'])}")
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


def _domain_terms(chunks: list[KnowledgeChunk], kb: KnowledgeBase) -> list[str]:
    from .knowledge import ACTIVE_ALIASES

    terms = set(DOMAIN_TERMS) | set(DOMAIN_PHRASES)
    terms |= {cue for cue, _ in EN_BRIDGE}
    terms |= {cue for cue, _ in SYNONYM_EXPANSIONS}
    for c in chunks:
        if not c.base_doc_id.startswith("ACT-"):
            terms |= {fold_vietnamese(t) for t in c.tags}
    for alias, _ in ACTIVE_ALIASES:
        terms.add(alias)
    for name in kb.names.values():
        first = fold_vietnamese(re.split(r"[(/,]", re.sub(r"^#\d+\s*", "", name))[0]).strip()
        if first:
            terms.add(first)
    # Two-letter terms ('ha', 'mi'), anything starting with a number and everyday words are
    # too ambiguous to count as evidence.
    return sorted(
        t for t in terms if len(t) >= 3 and not t[0].isdigit() and t not in GENERIC_TERMS
    )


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
        # An active's card is headed by its name; a document section by its own heading.
        headings = [c.title if c.base_doc_id.startswith("ACT-") else c.section for c in self.chunks]
        self.heading_index = _Bm25([_tokenize(h) for h in headings])
        self.phrase_index = _Bm25([_phrases(c.text) for c in self.chunks])
        self.question_index = _Bm25(
            [[t for q in c.questions for t in [*_tokenize(q), *_phrases(q)]] for c in self.chunks]
        )
        self._dense_vectors: list[list[float]] | None = None
        self._dense_hash: str | None = None
        self._dense_lock = threading.Lock()
        self._dense_building = False
        self._dense_failed_at: float | None = None
        self.domain_terms = _domain_terms(self.chunks, kb)
        self.question_pairs = [
            {p for q in c.questions for p in _phrases(q)} - QUESTION_FILLER for c in self.chunks
        ]

    def _corpus_fingerprint(self) -> str:
        h = hashlib.sha256()
        h.update(settings.ai_embedding_model.encode("utf-8"))
        for c in self.chunks:
            h.update(c.doc_id.encode("utf-8"))
            h.update(c.text.encode("utf-8"))
        return h.hexdigest()[:20]

    def _dense_cooling_down(self) -> bool:
        return self._dense_failed_at is not None and time.monotonic() - self._dense_failed_at < DENSE_RETRY_AFTER_S

    def _fetch_embeddings(
        self, texts: list[str], client: httpx.Client | None = None, timeout: float = 20.0
    ) -> list[list[float]] | None:
        if not settings.openrouter_api_key or not settings.ai_embedding_model:
            return None
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "HTTP-Referer": settings.frontend_url,
            "X-Title": "SkinRoutine AI Embeddings",
        }
        http = client or httpx.Client(timeout=timeout)
        try:
            vectors: list[list[float]] = []
            # Batch 32 texts per call to respect payload limits cleanly
            for i in range(0, len(texts), 32):
                batch = texts[i : i + 32]
                resp = http.post(
                    OPENROUTER_EMBED_URL,
                    json={"model": settings.ai_embedding_model, "input": batch, "encoding_format": "float"},
                    headers=headers,
                    timeout=timeout,
                )
                if resp.status_code != 200:
                    log.warning("OpenRouter embeddings returned HTTP %s", resp.status_code)
                    self._dense_failed_at = time.monotonic()
                    return None
                data = resp.json().get("data", [])
                if len(data) != len(batch):
                    self._dense_failed_at = time.monotonic()
                    return None
                data_sorted = sorted(data, key=lambda x: x.get("index", 0))
                vectors.extend(item["embedding"] for item in data_sorted)
            return vectors
        except Exception as exc:
            log.warning("OpenRouter embeddings unavailable, falling back to sparse RRF: %s", exc)
            self._dense_failed_at = time.monotonic()
            return None
        finally:
            if client is None:
                http.close()

    @property
    def dense_ready(self) -> bool:
        return self._dense_vectors is not None and self._dense_hash == self._corpus_fingerprint()

    def _try_load_dense_cache(self) -> list[list[float]] | None:
        fp = self._corpus_fingerprint()
        if self._dense_vectors is not None and self._dense_hash == fp:
            return self._dense_vectors
        if EMBED_CACHE_PATH.exists():
            try:
                cached = json.loads(EMBED_CACHE_PATH.read_text(encoding="utf-8"))
                if cached.get("fingerprint") == fp and len(cached.get("vectors", [])) == self.N:
                    self._dense_vectors, self._dense_hash = cached["vectors"], fp
                    return self._dense_vectors
            except Exception:
                pass
        return None

    def build_dense_index(self, client: httpx.Client | None = None) -> bool:
        """Embed every chunk (or load the cached vectors). Returns whether dense search is ready."""
        if self._try_load_dense_cache() is not None:
            return True
        fp = self._corpus_fingerprint()
        vectors = self._fetch_embeddings([c.text for c in self.chunks], client=client)
        if not vectors or len(vectors) != self.N:
            return False
        self._dense_vectors, self._dense_hash = vectors, fp
        try:
            EMBED_CACHE_PATH.write_text(
                json.dumps({"fingerprint": fp, "model": settings.ai_embedding_model, "vectors": vectors}),
                encoding="utf-8",
            )
        except Exception as exc:
            log.warning("Could not write embedding cache: %s", exc)
        return True

    def _ensure_dense_index(self, client: httpx.Client | None = None) -> list[list[float]] | None:
        """Vectors if the index is ready (or cached on disk). Otherwise start building it in the
        background (unless a recent failure says to wait) and let this request use sparse retrieval
        only, so a slow or broken embeddings API never holds up an answer."""
        if not settings.openrouter_api_key or not settings.ai_embedding_model:
            return None
        # Checked first: after a failure, even a ready index must not send the query to be embedded,
        # or every request waits out the embeddings timeout while the API is down.
        if self._dense_cooling_down():
            return None
        cached = self._try_load_dense_cache()
        if cached is not None:
            return cached
        with self._dense_lock:
            if self._dense_building:
                return None
            self._dense_building = True

        def build() -> None:
            try:
                self.build_dense_index(client=client)
            finally:
                self._dense_building = False

        threading.Thread(target=build, name="rag-dense-index", daemon=True).start()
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
        # Pairs from the question and from each added synonym text, never across the two.
        folded_query = fold_vietnamese(query)
        q_phrases = _phrases(query)
        for cue, exp in [*SYNONYM_EXPANSIONS, *EN_BRIDGE]:
            if _cue_in(cue, folded_query):
                q_phrases += _phrases(exp)
        from .ml_rag_ltr import load_ltr_weights

        ltr = load_ltr_weights()
        heading = self.heading_index.scores(q_tokens)
        phrase = self.phrase_index.scores(q_phrases)
        asked = self.question_index.scores([*q_tokens, *q_phrases], b=0.4)
        # Ordering uses all four (weights optimized via Supervised LTR); the off-topic gate keeps plain BM25.
        lexical = [
            bm25[i] + ltr.heading_weight * heading[i] + ltr.phrase_weight * phrase[i] + ltr.question_weight * asked[i]
            for i in range(self.N)
        ]
        asks_about_safety = any(_cue_in(cue, folded_query) for cue in SAFETY_CUES)
        q_ng = _char_ngrams(expanded)
        q_ng_norm = math.sqrt(sum(v * v for v in q_ng.values()))
        ngram_sims = [_cosine_sparse(q_ng, q_ng_norm, c.ngram_tf, c.ngram_norm) for c in self.chunks]

        dense_sims: list[float] | None = None
        if use_dense and settings.openrouter_api_key and settings.ai_embedding_model:
            corpus_vecs = self._ensure_dense_index(client=client)
            if corpus_vecs is not None:
                norm_q = re.sub(r"\s+", " ", query.strip().lower())
                cache_key = (settings.ai_embedding_model, norm_q)
                qv = _query_embed_cache.get(cache_key)
                if qv is None:
                    q_vecs = self._fetch_embeddings([query], client=client, timeout=8.0)
                    if q_vecs and len(q_vecs) == 1:
                        qv = q_vecs[0]
                        _query_embed_cache.set(cache_key, qv)
                if qv is not None:
                    dense_sims = [_cosine_dense(qv, dv) for dv in corpus_vecs]

        # Sections that list sources ('Bằng chứng lâm sàng & Nguồn trích dẫn (PubMed)') answer a question
        # only when the user asks for sources; otherwise they rank below the sections that explain.
        wants_sources = _REFERENCE_QUERY.search(fold_vietnamese(query)) is not None

        # Build ranks for RRF fusion (with Metadata Filter + safe automatic fallback to full corpus)
        def _rank_candidates(cand_idx: list[int]) -> tuple[list[int], dict[int, float], float, float, float]:
            b_ranked = sorted(cand_idx, key=lambda i: lexical[i], reverse=True)
            n_ranked = sorted(cand_idx, key=lambda i: ngram_sims[i], reverse=True)
            scores_map: dict[int, float] = {i: 0.0 for i in cand_idx}
            for rank, idx in enumerate(b_ranked[:25]):
                if lexical[idx] > 0:
                    scores_map[idx] += ltr.lexical_rrf_weight / (rank + ltr.rrf_k)
            for rank, idx in enumerate(n_ranked[:25]):
                if ngram_sims[idx] > 0.05:
                    scores_map[idx] += ltr.ngram_rrf_weight / (rank + ltr.rrf_k)
            if dense_sims is not None:
                d_ranked = sorted(cand_idx, key=lambda i: dense_sims[i], reverse=True)
                for rank, idx in enumerate(d_ranked[:25]):
                    if dense_sims[idx] > 0.25:
                        scores_map[idx] += 1.4 / (rank + ltr.rrf_k)
            for idx in cand_idx:
                c = self.chunks[idx]
                if c.doc_type != "actives_and_layering" and bm25[idx] >= 2.0:
                    scores_map[idx] += ltr.non_active_doc_boost
                tag_tokens = set(_tokenize(" ".join(c.tags) + " " + c.title))
                overlap = len(raw_q_tokens & tag_tokens)
                if overlap > 0 and bm25[idx] > 0:
                    scores_map[idx] += min(ltr.tag_boost_cap, ltr.tag_boost_per_overlap * overlap)
                if not wants_sources and _is_reference_section(c.section):
                    scores_map[idx] *= 0.5
                if not asks_about_safety and c.section.lower().startswith(SAFETY_HEADINGS):
                    scores_map[idx] *= SAFETY_WEIGHT
            ranked = sorted(cand_idx, key=lambda i: scores_map[i], reverse=True)
            b_best = max((bm25[i] for i in cand_idx), default=0.0)
            n_best = max((ngram_sims[i] for i in cand_idx), default=0.0)
            d_best = max((dense_sims[i] for i in cand_idx), default=0.0) if dense_sims is not None else 0.0
            return ranked, scores_map, b_best, n_best, d_best

        all_indices = list(range(self.N))
        filter_applied = False
        if doc_types:
            filtered_indices = [i for i, c in enumerate(self.chunks) if c.doc_type in doc_types]
            final_ranked, rrf_scores, best_bm25, best_ng, best_dense = _rank_candidates(filtered_indices)
            keeps_the_best = max((lexical[i] for i in filtered_indices), default=0.0) >= FILTER_MIN_SHARE * max(lexical, default=0.0)
            if filtered_indices and keeps_the_best and (best_bm25 >= 4.5 or best_dense >= 0.55):
                filter_applied = True
            else:
                final_ranked, rrf_scores, best_bm25, best_ng, best_dense = _rank_candidates(all_indices)
        else:
            final_ranked, rrf_scores, best_bm25, best_ng, best_dense = _rank_candidates(all_indices)

        # Out-of-corpus gate: the question must use skincare vocabulary AND match the documents,
        # or read like one of the everyday questions a section answers.
        # Guard 'da đầu' (scalp) so it never folds into 'da dau' (oily facial skin).
        folded_q = fold_vietnamese(re.sub(r"\bda\s+đầu\b", "scalp", query.lower()))
        is_non_facial_oos = bool(
            re.search(
                r"\b(?:dau goi|dau xa|u toc|duong toc|toc tay|toc nhuom|toc kho xo|che ngon|tri gau|rung toc|shampoo|conditioner|hair mask|dandruff|scalp|"
                r"tiem filler|filler|botox|cang chi|nang co|tiem meso|nang mui|cat mi|don cam|hut mo|phau thuat tham my)\b",
                folded_q,
            )
            and not re.search(r"\b(?:da mat|kcn|kem chong nang|serum|retinol|bha|aha|skincare)\b", folded_q)
        )
        has_domain_evidence = (not is_non_facial_oos) and any(_cue_in(term, folded_q) for term in self.domain_terms)
        # Dense similarity alone is not evidence: embeddings of unrelated sentences can still score
        # high, so it counts only for a question that uses skincare vocabulary. A question worded
        # like one the documents already answer is enough on its own.
        query_pairs = set(_phrases(query))
        like_a_known_question = (not is_non_facial_oos) and any(len(query_pairs & pairs) >= 2 for pairs in self.question_pairs)
        sufficient = (not is_non_facial_oos) and (
            like_a_known_question
            or (has_domain_evidence and (best_dense >= 0.55 or best_bm25 >= 3.0 or best_ng >= 0.20))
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
                        "body": c.text.split("\n", 1)[1] if c.text.startswith("[Nhóm:") and "\n" in c.text else c.text,
                        "content": c.full_context,
                        "parent_safety": c.parent_safety,
                        "rrf_score": round(rrf_scores[idx], 5),
                        "bm25": round(bm25[idx], 3),
                        "source_id": c.source_id,
                        "source_url": c.source_url,
                    }
                )

        return {
            "sufficient_evidence": sufficient and len(hits) > 0,
            "dense_used": dense_sims is not None,
            "filter_applied": filter_applied,
            "filtered_doc_types": sorted(doc_types) if (doc_types and filter_applied) else [],
            "best_bm25": round(best_bm25, 3),
            "best_ngram": round(best_ng, 3),
            "hits": hits,
        }


_REFERENCE_SECTION = re.compile(r"\b(?:nguon|bang chung|pubmed|tham khao|references?|sources?)\b")
_REFERENCE_QUERY = re.compile(
    r"\b(?:nguon|bang chung|nghien cuu|pubmed|pmid|tham khao|trich dan|references?|sources?|studies|study|evidence|citations?)\b"
)


@functools.lru_cache(maxsize=1024)
def _is_reference_section(section: str) -> bool:
    return _REFERENCE_SECTION.search(fold_vietnamese(section)) is not None


COHERE_RERANK_URL = "https://api.cohere.com/v2/rerank"
JINA_RERANK_URL = "https://api.jina.ai/v1/rerank"
OPENROUTER_RERANK_URL = "https://openrouter.ai/api/v1/rerank"
DEFAULT_COHERE_RERANK_MODEL = "rerank-multilingual-v3.0"
DEFAULT_JINA_RERANK_MODEL = "jina-reranker-v2-base-multilingual"
DEFAULT_OPENROUTER_RERANK_MODEL = "cohere/rerank-5-fast"
RERANK_RETRY_AFTER_S = 300.0
RERANK_MIN_CONFIDENCE = 0.15
RERANK_NOISE_FLOOR = 0.08
CROSS_ENCODER_PROVIDERS = ("openrouter", "cohere", "jina")


class _TTLCache:
    """Thread-safe bounded LRU cache with TTL for query embeddings and cross-encoder reranks."""

    def __init__(self, maxsize: int = 256, ttl_s: float = 900.0) -> None:
        self._maxsize = maxsize
        self._ttl_s = ttl_s
        self._data: OrderedDict[Any, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: Any) -> Any:
        now = time.monotonic()
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self.misses += 1
                return None
            ts, val = entry
            if now - ts > self._ttl_s:
                del self._data[key]
                self.misses += 1
                return None
            self._data.move_to_end(key)
            self.hits += 1
            return val

    def set(self, key: Any, value: Any) -> None:
        now = time.monotonic()
        with self._lock:
            self._data[key] = (now, value)
            self._data.move_to_end(key)
            while len(self._data) > self._maxsize:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self.hits = 0
            self.misses = 0

    def size(self) -> int:
        with self._lock:
            return len(self._data)


_query_embed_cache = _TTLCache(maxsize=256, ttl_s=900.0)
_rerank_cache = _TTLCache(maxsize=256, ttl_s=900.0)


def clear_rag_caches() -> None:
    """Clear query embedding and rerank caches (useful in tests or after corpus updates)."""
    _query_embed_cache.clear()
    _rerank_cache.clear()


def rag_cache_stats() -> dict[str, int]:
    return {
        "embed_cache_size": _query_embed_cache.size(),
        "embed_cache_hits": _query_embed_cache.hits,
        "embed_cache_misses": _query_embed_cache.misses,
        "rerank_cache_size": _rerank_cache.size(),
        "rerank_cache_hits": _rerank_cache.hits,
        "rerank_cache_misses": _rerank_cache.misses,
    }


def passes_rerank_confidence(
    hits: list[dict[str, Any]],
    *,
    min_score: float = RERANK_MIN_CONFIDENCE,
) -> bool:
    """Reranker Confidence Gate: returns False only when a cross-encoder ran and top-1 scored below min_score."""
    if not hits:
        return False
    top_score = hits[0].get("rerank_score")
    if top_score is None:
        return True
    return float(top_score) >= min_score


def filter_rerank_noise(
    hits: list[dict[str, Any]],
    *,
    noise_floor: float = RERANK_NOISE_FLOOR,
) -> list[dict[str, Any]]:
    """Trim low-relevance trailing chunks when top-1 cross-encoder score is already high."""
    if len(hits) <= 1:
        return hits
    top_score = hits[0].get("rerank_score")
    if top_score is None or float(top_score) < 0.50:
        return hits
    kept = [hits[0]] + [
        h for h in hits[1:]
        if h.get("rerank_score") is None or float(h["rerank_score"]) >= noise_floor
    ]
    return kept

_rerank_failed_at: dict[str, float] = {}


def reset_rerank_cooldown() -> None:
    """Clear cross-encoder reranker failure cooldown and rerank cache (useful in tests or diagnostics)."""
    _rerank_failed_at.clear()
    _rerank_cache.clear()


def resolve_rerank_provider() -> str:
    """Active reranker backend: 'cohere' | 'jina' | 'openrouter' | 'llm' | 'off'."""
    pref = (settings.ai_rerank_provider or "auto").strip().lower()
    if pref == "off":
        return "off"
    if pref == "cohere":
        return "cohere" if settings.cohere_api_key else "off"
    if pref == "jina":
        return "jina" if settings.jina_api_key else "off"
    if pref == "openrouter":
        return "openrouter" if settings.openrouter_api_key else "off"
    if pref == "llm":
        return "llm" if (settings.openrouter_api_key and settings.ai_rerank_enabled) else "off"
    # auto: prefer dedicated cross-encoder keys, then OpenRouter Rerank when enabled
    if settings.cohere_api_key:
        return "cohere"
    if settings.jina_api_key:
        return "jina"
    if settings.ai_rerank_enabled and settings.openrouter_api_key:
        return "openrouter"
    return "off"


def _rerank_cooling_down(provider: str) -> bool:
    failed = _rerank_failed_at.get(provider)
    return failed is not None and (time.monotonic() - failed) < RERANK_RETRY_AFTER_S


_VI_TEENCODE_RE = re.compile(
    r"(?<!\w)(?:ko|dc|đc|hk|ntn|kcn|srm|lcl|tbc|skc|mn|trl|đc\s+ko|dc\s+ko|"
    r"k\s+(?:het|co|bi|can|nen|duoc|hết|có|bị|cần|nên|được|on|ổn|sao|thay|thấy))(?!\w)",
    re.IGNORECASE,
)
# Purely Vietnamese unaccented tokens (never English words) used to tell unaccented Vietnamese
# apart from English queries without hurting English cross-encoder reranking.
_VI_UNACCENTED_MARKERS = frozenset(
    {
        "khong", "duoc", "nhu", "nao", "sao", "phai", "lam", "boi", "thoa", "dung", "xai",
        "mun", "tham", "kem", "sua", "rua", "tay", "trang", "chong", "nang", "duong", "tri",
        "vay", "nha", "nhe", "cau", "minh", "thi", "nhieu", "nen", "voi", "cua", "cho", "sau",
        "truoc", "khi", "neu", "dau", "kho", "nhay", "hang", "rao", "thieu", "nuoc", "von",
        "cuc", "bung", "kich", "ung", "phan", "biet", "thu", "bao", "lau", "het", "moi", "hon",
        "hop", "vung", "chu", "tran", "mui", "lung", "nguc", "hoat", "thanh", "beo", "huong",
        "lieu", "diu", "manh", "yeu", "ngay", "dem", "buoi", "toi", "tuan", "thang", "cach",
        "xong", "thay", "lai", "cang", "bong", "troc", "ngua", "sam", "xin", "mau", "chan",
        "nhon", "tiet", "uong", "ngu", "khuya", "chua", "biet", "hoai",
    }
)


def is_unaccented_or_teencode_vi(query: str) -> bool:
    """True for unaccented Vietnamese or Vietnamese teencode/abbreviations.

    Multilingual cross-encoders (e.g. cohere/rerank-5-fast) often demote the right English KB chunk
    on unaccented Vietnamese or teencode, whereas our accent-folded BM25 + char 3-4-gram + LTR RRF
    handles them reliably. Clean accented Vietnamese and English queries return False so cross-encoder
    reranking still runs on them.
    """
    q = (query or "").strip()
    if not q:
        return False
    if _VI_TEENCODE_RE.search(q):
        return True
    # Any Vietnamese diacritic present (and no teencode above) -> clean accented Vietnamese
    if fold_vietnamese(q) != q.lower():
        return False
    words = re.findall(r"[a-z]+", q.lower())
    hits = sum(1 for w in words if w in _VI_UNACCENTED_MARKERS)
    return hits >= 2


def cross_encoder_rerank(
    query: str,
    hits: list[dict[str, Any]],
    *,
    top_n: int = 3,
    client: httpx.Client | None = None,
    timeout: float = 8.0,
) -> tuple[list[dict[str, Any]], str | None]:
    """Rerank already-verified RAG hits with a real Cross-Encoder (Cohere v2 or Jina v1).

    Returns (reranked_hits, provider_used). Falls back cleanly to (hits[:top_n], None)
    when no cross-encoder key is configured, during cooldown, or on any upstream error.
    """
    provider = resolve_rerank_provider()
    if provider not in ("cohere", "jina", "openrouter") or len(hits) <= 1:
        return hits[:top_n], None
    if _rerank_cooling_down(provider):
        return hits[:top_n], None

    if provider == "cohere":
        url = COHERE_RERANK_URL
        api_key = settings.cohere_api_key
        model = settings.ai_rerank_model or DEFAULT_COHERE_RERANK_MODEL
    elif provider == "jina":
        url = JINA_RERANK_URL
        api_key = settings.jina_api_key
        model = settings.ai_rerank_model or DEFAULT_JINA_RERANK_MODEL
    else:
        url = OPENROUTER_RERANK_URL
        api_key = settings.openrouter_api_key
        model = settings.ai_rerank_model or DEFAULT_OPENROUTER_RERANK_MODEL

    norm_q = re.sub(r"\s+", " ", query.strip().lower())
    doc_sig = tuple(h.get("doc_id", "") for h in hits)
    rc_key = (provider, model, norm_q, doc_sig, min(top_n, len(hits)))
    cached_order = _rerank_cache.get(rc_key)
    if cached_order is not None:
        by_id = {h.get("doc_id"): h for h in hits}
        rebuilt: list[dict[str, Any]] = []
        for did, rscore in cached_order:
            if did in by_id:
                hc = dict(by_id[did])
                if rscore is not None:
                    hc["rerank_score"] = rscore
                rebuilt.append(hc)
        if rebuilt:
            return filter_rerank_noise(rebuilt[:top_n]), provider

    documents = [
        f"{h.get('title', '')} — {h.get('section', '')}\n{h.get('body', h.get('content', ''))[:2200]}"
        for h in hits
    ]
    payload = {
        "model": model,
        "query": query,
        "documents": documents,
        "top_n": min(top_n, len(hits)),
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if provider == "openrouter":
        headers["HTTP-Referer"] = settings.frontend_url
        headers["X-Title"] = "SkinRoutine AI Rerank"
    http = client or httpx.Client(timeout=timeout)
    try:
        resp = http.post(url, json=payload, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            log.warning("%s rerank returned HTTP %s", provider, resp.status_code)
            _rerank_failed_at[provider] = time.monotonic()
            return hits[:top_n], None
        results = resp.json().get("results", [])
        if not isinstance(results, list) or not results:
            _rerank_failed_at[provider] = time.monotonic()
            return hits[:top_n], None
        ordered = sorted(results, key=lambda item: float(item.get("relevance_score", 0.0)), reverse=True)
        chosen: list[dict[str, Any]] = []
        seen_idx: set[int] = set()
        for item in ordered:
            idx = item.get("index")
            if isinstance(idx, int) and 0 <= idx < len(hits) and idx not in seen_idx:
                seen_idx.add(idx)
                hit_copy = dict(hits[idx])
                hit_copy["rerank_score"] = round(float(item.get("relevance_score", 0.0)), 5)
                chosen.append(hit_copy)
                if len(chosen) >= top_n:
                    break
        if not chosen:
            return hits[:top_n], None
        for i, h in enumerate(hits):
            if len(chosen) >= top_n:
                break
            if i not in seen_idx:
                chosen.append(dict(h))
        final_hits = chosen[:top_n]
        _rerank_cache.set(rc_key, [(h.get("doc_id", ""), h.get("rerank_score")) for h in final_hits])
        return filter_rerank_noise(final_hits), provider
    except Exception as exc:
        log.warning("%s rerank unavailable, falling back to RRF order: %s", provider, exc)
        _rerank_failed_at[provider] = time.monotonic()
        return hits[:top_n], None
    finally:
        if client is None:
            http.close()


@functools.lru_cache(maxsize=1)
def get_rag_store() -> HybridRagStore:
    return HybridRagStore(load_kb())
