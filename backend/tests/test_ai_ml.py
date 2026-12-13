"""Unit & integration tests for Phase-2 Supervised ML models (Intent Classifier, RAG LTR, SVD Dupe Finder)."""

from app.ai.ml_dupe_finder import InciDupeIndex
from app.ai.ml_intent import get_intent_classifier, reset_intent_classifier_cache
from app.ai.ml_rag_ltr import DEFAULT_LTR_WEIGHTS, load_ltr_weights, reset_ltr_weights_cache
from app.models import Category, Product
from app.scoring import analyze


def test_supervised_intent_classifier_loads_and_predicts_core_classes():
    reset_intent_classifier_cache()
    clf = get_intent_classifier()
    assert clf is not None, "Run `python scripts/train_ai_ml.py` to generate ml_intent_weights.json"
    assert clf.metrics.get("heldout_macro_f1", 0.0) >= 0.85

    cases = [
        ("Chào cậu Cica ơi", 0, "chitchat"),
        ("Gợi ý sữa rửa mặt cho da dầu dưới 300k", 0, "product_handoff"),
        ("Dùng Retinol chung với BHA buổi tối được không?", 2, "interaction_qa"),
        ("So sánh AHA và BHA loại nào tốt hơn?", 2, "compare_qa"),
        ("Khám routine sáng tối hiện tại giúp mình", 0, "routine_doctor"),
        ("Giá vàng hôm nay bao nhiêu tiền?", 0, "out_of_scope"),
    ]
    for query, ac, expected in cases:
        pred = clf.predict(query, active_count=ac)
        assert pred.label == expected, (query, pred)
        assert pred.confidence >= 0.55, (query, pred)


def test_rag_ltr_weights_artifact_is_valid_and_bounded():
    reset_ltr_weights_cache()
    w = load_ltr_weights()
    assert 0.3 <= w.heading_weight <= 2.5
    assert 0.2 <= w.phrase_weight <= 2.0
    assert 0.3 <= w.question_weight <= 2.5
    assert 1.0 <= w.lexical_rrf_weight <= 2.6
    assert 0.15 <= w.ngram_rrf_weight <= 1.2
    assert w.rrf_k == DEFAULT_LTR_WEIGHTS.rrf_k


def test_truncated_svd_dupe_finder_bridges_cross_derivative_formulas_and_respects_barrier():
    # Two Vitamin C serums using DIFFERENT derivative INCI names (zero exact active-token overlap)
    # plus a fragrant rival that must be excluded when has_barrier_damage=True.
    items = [
        Product(
            id="vitc-a",
            brand="BrandA",
            name="Brightening Vit C Serum A",
            category=Category.serum,
            price_vnd=650000,
            ingredients=["Aqua", "Propanediol", "3-O-Ethyl Ascorbic Acid", "Sodium Hyaluronate", "Tocopherol"],
        ),
        Product(
            id="vitc-b",
            brand="BrandB",
            name="Gentle Glow Derivative Serum B",
            category=Category.serum,
            price_vnd=320000,
            ingredients=["Aqua", "Glycerin", "Ascorbyl Glucoside", "Hydrolyzed Hyaluronic Acid", "Tocopheryl Acetate"],
        ),
        Product(
            id="vitc-fragrant",
            brand="BrandC",
            name="Perfumed Vit C Serum C",
            category=Category.serum,
            price_vnd=300000,
            ingredients=["Aqua", "Propanediol", "3-O-Ethyl Ascorbic Acid", "Sodium Hyaluronate", "Parfum"],
        ),
        Product(
            id="plain-oil",
            brand="BrandD",
            name="Pure Mineral Oil",
            category=Category.serum,
            price_vnd=250000,
            ingredients=["Paraffinum Liquidum", "Isopropyl Myristate", "BHT"],
        ),
        Product(
            id="clay-mask",
            brand="BrandE",
            name="Kaolin Clay",
            category=Category.moisturizer,
            price_vnd=200000,
            ingredients=["Aqua", "Kaolin", "Bentonite", "Zinc Oxide"],
        ),
    ]
    analyzed = [(p, analyze(p)) for p in items]
    idx = InciDupeIndex(analyzed, svd_dim=4)
    assert "vitc-a" in idx.latent_vecs

    # Cross-derivative latent similarity should be higher than unrelated mineral oil
    assert idx._latent_cosine("vitc-a", "vitc-b") > idx._latent_cosine("vitc-a", "plain-oil")

    # With barrier damage enabled, the fragrant dupe must be excluded and gentle derivative B wins!
    dupes = idx.find_dupes(items[0], cheaper_only=True, has_barrier_damage=True, top_k=3)
    ids = [d.product.id for d in dupes]
    assert "vitc-b" in ids
    assert "vitc-fragrant" not in ids
