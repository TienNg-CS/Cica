"""Lightweight Supervised Intent & Out-of-Scope Classifier (Pure NumPy + JSON weights).

Architecture:
  - Feature extractor: Accent-folded word unigrams + word bigrams + char 3-4 grams (TF-IDF)
    augmented with 5 structural domain indicators (active count, price cue, question mark,
    normalized length, known brand cue).
  - Model: L2-regularized Multinomial Softmax Logistic Regression trained via gradient descent
    with momentum on stratified train/held-out splits.
  - Safety invariant: NEVER overrides deterministic Layer-1 `medical_stop` or `skin_quiz`.
    Acts as a calibrated fallback classifier (`confidence >= 0.72`) for ambiguous/colloquial
    inputs that slip past rule heuristics, and flags high-confidence `out_of_scope` queries.
"""

from __future__ import annotations

import functools
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from ..scoring.kb import fold_vietnamese

INTENT_CLASSES: tuple[str, ...] = (
    "knowledge_qa",
    "active_qa",
    "compare_qa",
    "interaction_qa",
    "product_handoff",
    "routine_doctor",
    "chitchat",
    "out_of_scope",
)

WEIGHTS_PATH = Path(__file__).resolve().parent / "data" / "ml_intent_weights.json"

_WORD_RE = re.compile(r"[a-z0-9]+")
_PRICE_RE = re.compile(r"\b\d+\s*(?:k|tr|trieu|nghin|ngan|vnd|d)\b|\b(?:duoi|under|tam|khoang)\s+\d")
_KNOWN_BRAND_TOKENS = frozenset(
    {
        "cerave", "paula", "laroche", "lrp", "obagi", "ordinary", "bioderma", "klairs",
        "cosrx", "anessa", "skin1004", "eucerin", "cocoon", "svr", "martiderm", "vichy",
        "avene", "kiehl", "innisfree", "drceutics", "cetaphil", "simple", "torriden",
        "melano", "effaclar", "cicaplast", "anthelios", "garnier", "loreal",
    }
)


_SHOP_RE = re.compile(
    r"\b(?:goi y|tim|mua|de xuat|chon giup|cho to 1|dupe|ban dupe|review|recommend|suggest|find|audit ingredients|trong kho|gia mem|gia binh dan|under\s+\d|duoi\s+\d)\b"
)
_PROD_CAT_RE = re.compile(
    r"\b(?:sua rua mat|srm|kem chong nang|kcn|kem duong|kem mat|serum|toner|xit khoang|mat na|dau tay trang|tay trang|mieng dan mun|gel cham mun|cleanser|moisturizer|sunscreen|lotion|essence)\b"
)
_COMPARE_RE = re.compile(
    r"\b(?:so sanh|khac nhau|khac gi|nen chon|loai nao em|loai nao tot hon|vs|compare|difference|gentler|better|hay\s+[a-z0-9]+\s+(?:cho|tri|mo))\b"
)
_INTERACT_RE = re.compile(
    r"\b(?:dung chung|xai chung|boi chung|ket hop|xung dot|ky voi|mix|together|combine|conflict|layer\b.*\bwith|cung buoi|cung luc|cung toi|roi boi)\b"
)
_ROUTINE_DOC_RE = re.compile(
    r"\b(?:kham routine|cham diem|kiem tra routine|danh gia routine|danh gia cac san pham|review routine|sua routine|soi loi|bo san pham.*(?:sang toi|da chon)|(?:audit|check|grade|review|diagnose) my|routine hien tai|routine da luu|routine cua|routine dang dung)\b"
)
_CHITCHAT_RE = re.compile(
    r"\b(?:xin chao|chao|hello|hi|hiii|alo|cam on|thank|thanks|tam biet|bye|goodbye|ten la gi|la ai|khoe khong|who are you|how are you|what can you|lam duoc nhung gi|co phai ai|okela|hihi|oke)\b"
)
_EDU_HOW_WHY_RE = re.compile(
    r"\b(?:tai sao|vi sao|phan biet|cach|thu tu|bao lau|co can|co nen|co bi|dau hieu|ky hieu|how do|why does|do i need|what order|difference between|tell\b.*\bapart|xu ly sao|lam the nao|nhu the nao|o trong nha|anh huong|nhan biet|co phai con)\b"
)
_ACTIVE_DEF_RE = re.compile(
    r"\b(?:la gi|la chat gi|la hoat chat gi|tac dung|cong dung|what is|what does|tell me about|good for)\b"
)
_SKINCARE_RE = re.compile(
    r"\b(?:da (?:dau|kho|hon hop|nhay cam|mun|thuong|mong|yeu|kich ung|lao hoa|nam|tham|mat|ga|bi)|lan da|cham soc da|duong da|hang rao da|cho da|tren da|mun|tham|nam|serum|toner|kem|kcn|chong nang|sua rua mat|srm|tay trang|hang rao|barrier|routine|hoat chat|inci|retinol|retinal|retinoids?|bha|aha|pha|lha|niacinamide|vitamin|pdrn|exosomes?|spicules?|ceramides?|skin|acne|sunscreen|cleanser|moisturizer|purging|pilling|peel|patch test|skin cycling|spf|pao|malassezia|pie|pih|lcl|lo chan long|nep nhan|son duong|duong mi|day sung|dat set|kaolin|bentonite|squalane|ectoin|urea|thiamidol|melasyl|azelaic|tranexamic|bakuchiol|idebenone|coq10|hocl|nad|nmn|liposomes?|sulfur|luu huynh|bpo|benzoyl|salicylic|glycolic|lactic|mandelic|arbutin|kojic|peptides?|panthenol|glucan|haloxyl|caffeine|hydrocolloid|micellar|hyaluronic|ha\b|b5\b)\b"
)
_SCALP_RE = re.compile(r"\b(?:dau goi|tri gau|nam da dau|rung toc|shampoo|dandruff|scalp)\b")


def extract_text_features(
    text: str,
    *,
    active_count: int = 0,
) -> dict[str, float]:
    """Build sparse feature dict combining word 1-2 grams, char 4-grams, and domain cues."""
    folded = fold_vietnamese(text or "").strip()
    words = _WORD_RE.findall(folded)
    feats: Counter[str] = Counter()

    # Word unigrams & bigrams
    for w in words:
        if len(w) >= 2:
            feats[f"w:{w}"] += 1.0
    for i in range(len(words) - 1):
        feats[f"b:{words[i]}_{words[i + 1]}"] += 1.0

    # Char 4-grams for typo/teencode robustness (compact, lower variance than 3-grams)
    compact = f" {folded} "
    for i in range(max(0, len(compact) - 3)):
        g = compact[i : i + 4]
        if g.strip():
            feats[f"c4:{g}"] += 0.4

    # Structural & domain indicators (normalized in their own block so lexical length cannot drown them)
    has_brand = any(w in _KNOWN_BRAND_TOKENS for w in words)
    has_price = bool(_PRICE_RE.search(folded))
    has_shop = bool(_SHOP_RE.search(folded))
    has_prod_cat = bool(_PROD_CAT_RE.search(folded))
    has_compare = bool(_COMPARE_RE.search(folded))
    has_interact = bool(_INTERACT_RE.search(folded))
    has_routine_doc = bool(_ROUTINE_DOC_RE.search(folded))
    has_chitchat = bool(_CHITCHAT_RE.search(folded))
    has_edu = bool(_EDU_HOW_WHY_RE.search(folded))
    has_active_def = bool(_ACTIVE_DEF_RE.search(folded))
    has_scalp = bool(_SCALP_RE.search(folded))
    in_domain = (bool(_SKINCARE_RE.search(folded)) or active_count > 0 or has_brand) and not has_scalp

    if active_count == 1:
        feats["__act_1__"] = 1.0
    elif active_count >= 2:
        feats["__act_2p__"] = 1.5
    if active_count == 0:
        feats["__act_0__"] = 1.0
    if has_price:
        feats["__has_price__"] = 1.6
    if has_brand:
        feats["__has_brand__"] = 1.6
    if has_brand and has_compare:
        feats["__brand_compare__"] = 2.0
    if has_shop and not has_routine_doc:
        feats["__has_shop__"] = 1.6
    if (
        has_prod_cat
        and bool(re.search(r"\b(?:nao|tot|duoi|under|trong kho|gia|em diu|cho da|recommend|suggest|find|goi y|tim|mua|chon|review|dupe)\b", folded))
        and not has_edu
        and not has_routine_doc
    ):
        feats["__prod_seek__"] = 1.8
    if has_compare and not has_brand:
        feats["__has_compare__"] = 1.7
    if has_interact and not has_routine_doc:
        feats["__has_interact__"] = 1.8
    if has_routine_doc:
        feats["__has_routine_doc__"] = 2.2
    if has_chitchat and not in_domain:
        feats["__has_chitchat__"] = 2.0
    if has_edu and not has_shop and not has_interact and not has_routine_doc:
        feats["__has_edu__"] = 1.6
    if has_active_def and active_count >= 1 and not has_edu and not has_compare and not has_interact and not has_shop:
        feats["__active_def__"] = 2.0
    if in_domain:
        feats["__in_domain__"] = 1.3
    else:
        feats["__out_domain__"] = 1.8
    if has_scalp:
        feats["__scalp_oos__"] = 2.0
    if len(words) <= 5 and not in_domain:
        feats["__short_oos_chat__"] = 1.0
    return dict(feats)


def _normalize_feature_blocks(vec: np.ndarray, struct_mask: np.ndarray) -> np.ndarray:
    """L2-normalize lexical/char features and structural domain cues independently."""
    out = vec.copy()
    text_mask = ~struct_mask
    t_norm = float(np.linalg.norm(out[text_mask]))
    if t_norm > 0.0:
        out[text_mask] = (out[text_mask] / t_norm) * 0.55
    s_norm = float(np.linalg.norm(out[struct_mask]))
    if s_norm > 0.0:
        out[struct_mask] = (out[struct_mask] / s_norm) * 0.85
    return out


@dataclass(frozen=True)
class IntentPrediction:
    label: str
    confidence: float
    probabilities: dict[str, float]


class SupervisedIntentClassifier:
    """Pure-NumPy Multinomial Softmax Classifier backed by JSON weights."""

    def __init__(
        self,
        classes: list[str],
        vocab: dict[str, int],
        idf: list[float],
        weights: np.ndarray,
        bias: np.ndarray,
        metrics: dict[str, Any] | None = None,
    ) -> None:
        self.classes = list(classes)
        self.vocab = dict(vocab)
        self.idf = np.asarray(idf, dtype=np.float32)
        self.weights = np.asarray(weights, dtype=np.float32)  # shape (C, V)
        self.bias = np.asarray(bias, dtype=np.float32)  # shape (C,)
        self.metrics = metrics or {}
        self._struct_mask = np.zeros(len(self.vocab), dtype=bool)
        for k, idx in self.vocab.items():
            if k.startswith("__"):
                self._struct_mask[idx] = True

    def _vectorize(self, text: str, active_count: int = 0) -> np.ndarray:
        raw = extract_text_features(text, active_count=active_count)
        vec = np.zeros(len(self.vocab), dtype=np.float32)
        for feat, tf in raw.items():
            idx = self.vocab.get(feat)
            if idx is not None and tf > 0:
                if self._struct_mask[idx]:
                    vec[idx] = float(tf)
                else:
                    vec[idx] = (1.0 + math.log(tf)) * self.idf[idx]
        return _normalize_feature_blocks(vec, self._struct_mask)

    def predict(self, text: str, *, active_count: int = 0) -> IntentPrediction:
        x = self._vectorize(text, active_count=active_count)
        logits = self.weights @ x + self.bias
        logits = logits - float(np.max(logits))
        exp_l = np.exp(logits)
        probs = exp_l / float(np.sum(exp_l))
        best_idx = int(np.argmax(probs))
        return IntentPrediction(
            label=self.classes[best_idx],
            confidence=round(float(probs[best_idx]), 4),
            probabilities={c: round(float(probs[i]), 4) for i, c in enumerate(self.classes)},
        )

    def to_payload(self) -> dict[str, Any]:
        return {
            "version": 1,
            "classes": self.classes,
            "vocab": self.vocab,
            "idf": [round(float(v), 5) for v in self.idf],
            "weights": [[round(float(v), 5) for v in row] for row in self.weights],
            "bias": [round(float(v), 5) for v in self.bias],
            "metrics": self.metrics,
        }

    def save(self, path: Path = WEIGHTS_PATH) -> None:
        payload = self.to_payload()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def from_payload(cls, data: dict[str, Any]) -> SupervisedIntentClassifier | None:
        try:
            return cls(
                classes=data["classes"],
                vocab={k: int(v) for k, v in data["vocab"].items()},
                idf=data["idf"],
                weights=np.asarray(data["weights"], dtype=np.float32),
                bias=np.asarray(data["bias"], dtype=np.float32),
                metrics=data.get("metrics") or {},
            )
        except Exception:
            return None

    @classmethod
    def load(cls, path: Path = WEIGHTS_PATH) -> SupervisedIntentClassifier | None:
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls.from_payload(data)
        except Exception:
            return None


def train_intent_classifier(
    samples: list[tuple[str, str, int]],
    *,
    classes: tuple[str, ...] = INTENT_CLASSES,
    min_df: int = 2,
    max_features: int = 1600,
    lr: float = 0.9,
    l2: float = 2e-4,
    epochs: int = 450,
) -> SupervisedIntentClassifier:
    """Train L2-regularized Multinomial Softmax Regression on (text, label, active_count)."""
    class_to_idx = {c: i for i, c in enumerate(classes)}
    raw_feats = [extract_text_features(txt, active_count=ac) for txt, _, ac in samples]

    df: Counter[str] = Counter()
    for fdict in raw_feats:
        for k in fdict:
            df[k] += 1

    # Always keep structural __*__ features + top-DF lexical/char features
    structural = [k for k in df if k.startswith("__")]
    lexical = [k for k, c in df.most_common() if c >= min_df and not k.startswith("__")]
    selected = list(dict.fromkeys([*structural, *lexical[: max(1, max_features - len(structural))]]))
    vocab = {k: i for i, k in enumerate(selected)}

    n = len(samples)
    v = len(vocab)
    c_cnt = len(classes)
    idf = np.array(
        [1.0 if k.startswith("__") else (math.log((n + 1.0) / (df[k] + 1.0)) + 1.0) for k in selected],
        dtype=np.float32,
    )
    struct_mask = np.array([k.startswith("__") for k in selected], dtype=bool)

    X = np.zeros((n, v), dtype=np.float32)
    y = np.zeros(n, dtype=np.int64)
    for row_i, ((_, lbl, _), fdict) in enumerate(zip(samples, raw_feats)):
        y[row_i] = class_to_idx[lbl]
        for k, tf in fdict.items():
            idx = vocab.get(k)
            if idx is not None and tf > 0:
                if struct_mask[idx]:
                    X[row_i, idx] = float(tf)
                else:
                    X[row_i, idx] = (1.0 + math.log(tf)) * idf[idx]
        X[row_i] = _normalize_feature_blocks(X[row_i], struct_mask)

    # Balanced class weights so smaller classes (routine_doctor, chitchat) get equal recall
    counts = np.bincount(y, minlength=c_cnt).astype(np.float32)
    class_w = np.where(counts > 0, n / (c_cnt * np.maximum(counts, 1.0)), 1.0).astype(np.float32)
    sample_w = class_w[y]  # (n,)
    sample_w /= float(np.mean(sample_w))

    Y_onehot = np.zeros((n, c_cnt), dtype=np.float32)
    Y_onehot[np.arange(n), y] = 1.0

    W = np.zeros((c_cnt, v), dtype=np.float32)
    b = np.zeros(c_cnt, dtype=np.float32)
    vW = np.zeros_like(W)
    vb = np.zeros_like(b)
    momentum = 0.85

    for ep in range(epochs):
        logits = X @ W.T + b  # (n, C)
        logits -= np.max(logits, axis=1, keepdims=True)
        exp_l = np.exp(logits)
        probs = exp_l / np.sum(exp_l, axis=1, keepdims=True)

        diff = (probs - Y_onehot) * sample_w[:, None] / float(n)  # (n, C)
        gW = diff.T @ X + l2 * W
        gb = np.sum(diff, axis=0)

        step = lr / (1.0 + 0.002 * ep)
        vW = momentum * vW - step * gW
        vb = momentum * vb - step * gb
        W += vW
        b += vb

    return SupervisedIntentClassifier(
        classes=list(classes),
        vocab=vocab,
        idf=idf.tolist(),
        weights=W,
        bias=b,
    )


def evaluate_intent_classifier(
    clf: SupervisedIntentClassifier,
    samples: list[tuple[str, str, int]],
) -> dict[str, Any]:
    """Compute Accuracy, Macro-F1, and per-class Precision/Recall/F1 on held-out samples."""
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    correct = 0
    errors: list[dict[str, Any]] = []

    for txt, gold, ac in samples:
        pred = clf.predict(txt, active_count=ac)
        if pred.label == gold:
            correct += 1
            tp[gold] += 1
        else:
            fp[pred.label] += 1
            fn[gold] += 1
            errors.append({"text": txt, "gold": gold, "pred": pred.label, "conf": pred.confidence})

    per_class: dict[str, dict[str, float]] = {}
    f1s: list[float] = []
    present = sorted({g for _, g, _ in samples})
    for c in present:
        p = tp[c] / max(1, tp[c] + fp[c])
        r = tp[c] / max(1, tp[c] + fn[c])
        f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
        per_class[c] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}
        f1s.append(f1)

    return {
        "n": len(samples),
        "accuracy": round(correct / max(1, len(samples)), 4),
        "macro_f1": round(sum(f1s) / max(1, len(f1s)), 4),
        "per_class": per_class,
        "errors": errors,
    }


_RUNTIME_CLASSIFIER: SupervisedIntentClassifier | None = None


def set_runtime_intent_classifier(clf: SupervisedIntentClassifier | None) -> None:
    """Hot-reload an in-memory trained classifier (e.g. loaded from DB or after API retrain)."""
    global _RUNTIME_CLASSIFIER
    _RUNTIME_CLASSIFIER = clf
    get_intent_classifier.cache_clear()


@functools.lru_cache(maxsize=1)
def get_intent_classifier() -> SupervisedIntentClassifier | None:
    if _RUNTIME_CLASSIFIER is not None:
        return _RUNTIME_CLASSIFIER
    return SupervisedIntentClassifier.load(WEIGHTS_PATH)


def reset_intent_classifier_cache() -> None:
    global _RUNTIME_CLASSIFIER
    _RUNTIME_CLASSIFIER = None
    get_intent_classifier.cache_clear()
