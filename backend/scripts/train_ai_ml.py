"""Unified Supervised ML Training, Held-out Evaluation & Regression-Gate Pipeline (Phase 2).

Trains & validates 3 lightweight CPU ML models with zero heavy GPU/pickle dependencies:
  1. Supervised Intent & Out-of-Scope Classifier (Multinomial Softmax -> ml_intent_weights.json)
  2. Hybrid RAG Learning-to-Rank Weight Optimizer (Coordinate Ascent -> ml_rag_ltr_weights.json)
  3. TruncatedSVD Latent Formulation Dupe Finder benchmark over the 969-SKU catalog

Also supports `--mine-feedback` to export thumbs-down (`vote = -1`) turns from `ai_feedback`
for closed-loop active learning.

Usage (from backend/):
  python scripts/train_ai_ml.py
  python scripts/train_ai_ml.py --mine-feedback feedback_queue.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import repository  # noqa: E402
from app.ai.active_learning import load_active_learning_overrides, mine_feedback_queue  # noqa: E402
from app.ai.knowledge import detect_actives  # noqa: E402
from app.ai.ml_dupe_finder import InciDupeIndex, _functional_tags, _norm_inci  # noqa: E402
from app.ai.ml_intent import (  # noqa: E402
    WEIGHTS_PATH as INTENT_WEIGHTS_PATH,
    evaluate_intent_classifier,
    reset_intent_classifier_cache,
    train_intent_classifier,
)
from app.ai.ml_rag_ltr import (  # noqa: E402
    DEFAULT_LTR_WEIGHTS,
    LTR_WEIGHTS_PATH,
    evaluate_ltr_weights,
    optimize_ltr_weights,
    precompute_query_features,
    reset_ltr_weights_cache,
    save_ltr_weights,
)
from app.ai.rag_store import get_rag_store, load_section_questions  # noqa: E402
from app.scoring import analyze  # noqa: E402
from app.scoring.kb import fold_vietnamese  # noqa: E402


# Curated, diverse base examples per class (Vietnamese, English, colloquial/unaccented).
# Stratified group split ensures unaccented/teencode variants NEVER cross train/held-out boundaries.
INTENT_SEED_EXAMPLES: dict[str, list[str]] = {
    "knowledge_qa": [
        "Phân biệt đẩy mụn purging và kích ứng breakout thế nào?",
        "Tại sao bôi kem chống nắng hay bị vón cục pilling?",
        "Cách phục hồi hàng rào bảo vệ da bị tổn thương sau peel?",
        "Thứ tự thoa các bước skincare chuẩn sáng tối là gì?",
        "Skin cycling 4 tối thực hiện như thế nào?",
        "Phân biệt thâm đỏ PIE và thâm đen PIH sau mụn?",
        "Cách nhũ hóa dầu tẩy trang đúng để không lên mụn ẩn?",
        "Ở trong nhà ngồi văn phòng có cần bôi kem chống nắng không?",
        "Bôi hyaluronic acid trên da khô có bị hút ẩm ngược không?",
        "Mụn nấm Malassezia nhận biết như thế nào và kiêng gì?",
        "Đeo khẩu trang nhiều bị nổi mụn cằm phải xử lý sao?",
        "Cetearyl Alcohol trong bảng thành phần có phải cồn khô không?",
        "Cách patch test hoạt chất mới an toàn cho da nhạy cảm?",
        "Kỹ thuật kẹp ẩm sandwich cho retinol làm như thế nào?",
        "Bao lâu thì thấy hiệu quả khi dùng hoạt chất trị thâm?",
        "Bụi mịn PM2.5 và ánh sáng xanh màn hình có làm nám da không?",
        "Đi bơi hồ clo nên chăm sóc da trước và sau thế nào?",
        "Cách sử dụng gel kỳ tẩy da chết gommage đúng cách?",
        "Viêm môi dị ứng do son dưỡng thì phải xử lý sao?",
        "Thứ tự ưu tiên 8 vấn đề da khi bị nhiều vấn đề cùng lúc?",
        "Cách dùng serum dưỡng mi tránh thâm hốc mắt prostaglandin?",
        "How do I repair a damaged skin barrier safely?",
        "What is the difference between purging and a breakout?",
        "Why does my sunscreen pill under makeup?",
        "What order should I apply toner serum moisturizer and sunscreen?",
        "Do I need to reapply sunscreen indoors every two hours?",
        "How do I tell fungal acne apart from closed comedones?",
        "Mặt hay đỏ bừng hai bên má là dấu hiệu gì?",
        "Nếp nhăn động và nếp nhăn tĩnh khác nhau thế nào?",
        "Lỗ chân lông hình giọt nước khác lỗ chân lông tròn sao?",
        "Mụn vừa vỡ có nên dán miếng dán mụn ngay không?",
        "Ký hiệu 12M PAO trên chai mỹ phẩm nghĩa là gì?",
        "Uống sữa bò ăn đồ ngọt có làm nổi mụn không?",
        "Thiếu ngủ thức khuya ảnh hưởng hàng rào da thế nào?",
        "Dày sừng nang lông da gà ở cánh tay chăm sóc ra sao?",
    ],
    "active_qa": [
        "Niacinamide là gì?",
        "Retinol có tác dụng gì cho da?",
        "Tranexamic Acid là gì và hợp loại da nào?",
        "PDRN cá hồi có công dụng gì?",
        "Azelaic Acid là hoạt chất gì?",
        "Ectoin có tác dụng gì cho da nhạy cảm?",
        "Melasyl 2-MNG là chất gì?",
        "Thiamidol có tác dụng gì với nám?",
        "Bakuchiol là gì?",
        "Exosome trong mỹ phẩm là gì?",
        "Hoạt chất PHA gluconolactone là gì?",
        "Bio-Spicule vi kim sinh học là gì?",
        "Hypochlorous Acid HOCl có tác dụng gì?",
        "Idebenone và CoQ10 có công dụng gì?",
        "Squalane là chất gì?",
        "Beta-Glucan và Panthenol B5 có tác dụng gì?",
        "Vitamin K và Haloxyl có tác dụng gì cho mắt?",
        "What is Niacinamide good for?",
        "What does Azelaic Acid do for acne?",
        "Tell me about Tranexamic Acid in skincare",
        "What is Bakuchiol?",
        "What is PDRN?",
        "LHA là hoạt chất gì?",
        "Ceramides 3:1:1 là gì?",
        "Copper Peptide GHK-Cu là gì?",
        "Lưu huỳnh Sulfur là gì?",
        "Benzoyl Peroxide là chất gì?",
        "NAD+ và NMN bôi da có tác dụng gì?",
        "Liposome trong mỹ phẩm là gì?",
        "Urea trong dưỡng ẩm là gì?",
    ],
    "compare_qa": [
        "So sánh Retinol và Retinal khác nhau điểm nào?",
        "AHA và BHA khác nhau như thế nào?",
        "Nên chọn Bakuchiol hay Retinol cho da nhạy cảm?",
        "BHA và LHA loại nào êm hơn cho da dầu nhạy cảm?",
        "So sánh Glycolic Acid, Lactic Acid và Mandelic Acid?",
        "Trị nám nên chọn Arbutin, Kojic Acid hay Thiamidol?",
        "So sánh Vitamin C L-AA nguyên chất và dẫn xuất dịu?",
        "Signal Peptide và Copper Peptide khác nhau sao?",
        "HA, B5 và Ceramide khác nhau như thế nào?",
        "Nên chọn BPO hay Lưu huỳnh Sulfur để chấm mụn?",
        "So sánh PHA và AHA cho da khô bong tróc?",
        "Nên dùng Niacinamide 5% hay 10% cho da nhạy cảm?",
        "So sánh Azelaic Acid và BHA cho da mụn ẩn?",
        "So sánh Tranexamic Acid và Alpha-Arbutin mờ thâm?",
        "Compare Retinol vs Retinal for beginners",
        "AHA vs BHA which is better for oily acne skin?",
        "Difference between Glycolic and Mandelic acid",
        "Compare Vitamin C L-AA vs THD Ascorbate",
        "Bakuchiol vs Retinol which is gentler?",
        "So sánh PDRN và Exosome phục hồi da?",
        "So sánh Ectoin và Vitamin B5 làm dịu da?",
        "Nên chọn Melasyl hay Thiamidol trị nám mảng?",
        "So sánh đất sét Kaolin và Bentonite?",
        "Giữa Mandelic Acid và PHA chọn loại nào cho da yếu?",
    ],
    "interaction_qa": [
        "Dùng Retinol chung với BHA cùng buổi tối được không?",
        "Kết hợp Benzoyl Peroxide với Vitamin C được không?",
        "Niacinamide dùng chung với Vitamin C được không?",
        "Copper Peptide có kỵ với AHA hay Vitamin C không?",
        "Retinol và Niacinamide xài chung một tối được không?",
        "Dùng chung Azelaic Acid và Tranexamic Acid có xung đột không?",
        "BPO và Retinol bôi cùng lúc có bị mất tác dụng không?",
        "Xịt HOCl rồi bôi Vitamin C ngay được không?",
        "Dùng Bio-Spicule chung tối với Retinol có sao không?",
        "Kết hợp AHA và BHA cùng buổi tối có nên không?",
        "PDRN dùng chung với Vitamin B5 được không?",
        "Thiamidol kết hợp với Melasyl có hợp nhau không?",
        "Dùng Sulfur chung với Retinol được không?",
        "Bakuchiol và Hyaluronic Acid có dùng cùng lúc được không?",
        "Can I use Retinol together with Niacinamide?",
        "Can I mix Vitamin C and Benzoyl Peroxide?",
        "Do AHA and Retinol conflict in the same routine?",
        "Can I layer Copper Peptide with Glycolic Acid?",
        "Retinol va BHA xai chung buoi toi duoc khong?",
        "Boi Azelaic Acid chung voi B5 co xung dot khong?",
        "Vitamin C voi Ferulic Acid ket hop co tot khong?",
        "Niacinamide va NAG dung chung duoc khong?",
        "Salicylic Acid voi Benzoyl Peroxide xai chung toi duoc khong?",
        "Spicule ket hop voi Exosome hay PDRN duoc khong?",
    ],
    "product_handoff": [
        "Gợi ý sữa rửa mặt dịu nhẹ cho da dầu dưới 300k",
        "Tìm kem chống nắng không cồn không hương liệu dưới 400k",
        "Có kem dưỡng ẩm phục hồi Ceramide nào dưới 350k không?",
        "Tìm serum chứa Niacinamide cho da dầu mụn dưới 500k",
        "Review bảng thành phần Paula's Choice BHA 2% giúp mình",
        "So sánh kem chống nắng Anessa với La Roche-Posay Anthelios",
        "Tìm bản dupe rẻ hơn của Paula's Choice BHA 2%",
        "Gợi ý chai tẩy trang Micellar cho da nhạy cảm dưới 250k",
        "Tìm sản phẩm chứa Tranexamic Acid mờ thâm dưới 450k",
        "Gợi ý kem mắt chứa Caffeine giảm bọng mắt",
        "Tìm mặt nạ đất sét Kaolin cho da dầu lỗ chân lông to",
        "Có miếng dán mụn Hydrocolloid nào tốt giá mềm không?",
        "Tìm chai toner PHA dịu nhẹ không hương liệu",
        "Review thành phần kem dưỡng La Roche-Posay Cicaplast B5",
        "Gợi ý serum PDRN phục hồi da mỏng đỏ",
        "Tìm sản phẩm chứa Melasyl hoặc Thiamidol trị thâm nám",
        "Có xịt khoáng HOCl sát khuẩn mụn nào trong kho không?",
        "Recommend a gentle fragrance-free cleanser under 300k",
        "Find a cheaper dupe for La Roche-Posay Cicaplast B5",
        "Suggest a fungal-acne safe moisturizer for oily skin",
        "Compare CeraVe Moisturizing Cream vs Cetaphil lotion",
        "Audit ingredients of Cosrx Snail 96 Mucin Essence",
        "Cho to 1 chai sua rua mat da dau duoi 250k",
        "Tim ban dupe re hon cua SkinCeuticals CE Ferulic",
        "Mua serum Vitamin C nao em diu cho da nhay cam duoi 400k",
        "Chon giup chai gel cham mun BPO 2.5% gia binh dan",
        "Tim chai kem duong khong huong lieu khong con kho",
        "Goi y dau tay trang de nhu hoa duoi 350k",
    ],
    "routine_doctor": [
        "Khám routine hiện tại của mình đi cậu",
        "Chấm điểm routine sáng tối đang dùng giúp mình",
        "Kiểm tra xem routine hiện tại của tớ có bị xung đột không",
        "Đánh giá routine đã lưu của mình xem thiếu bước nào",
        "Review routine của mình và chỉ ra chỗ cần sửa",
        "Xem giúp routine hiện tại của mình ổn chưa",
        "Khám routine giúp tớ với",
        "Routine hiện tại của mình có quá tải kích ứng không?",
        "Audit my saved AM PM routine please",
        "Check my current routine for active conflicts",
        "Grade my routine and tell me what to fix",
        "Review my saved skincare routine",
        "Diagnose my routine score",
        "Cham diem routine cua to xem bao nhieu diem",
        "Kiem tra routine hien tai cua minh giup cau",
        "Sua routine hien tai cho do kich ung",
        "Danh gia cac san pham trong routine cua minh",
        "Routine cua minh dang dung co bi trung hoat chat khong?",
        "Chấm điểm bộ sản phẩm sáng tối mình đã chọn",
        "Soi lỗi routine hiện tại giúp mình nhé",
    ],
    "chitchat": [
        "Chào cậu",
        "Xin chào Cica ơi",
        "Hello bạn",
        "Hiii",
        "Cậu tên là gì?",
        "Bạn là ai vậy?",
        "Cậu làm được những gì?",
        "Cậu khỏe không?",
        "Cảm ơn cậu nhiều nha",
        "Thanks bạn nhé, mình hiểu rồi",
        "Oke cảm ơn Cica",
        "Tạm biệt cậu nha",
        "Bye bye hẹn gặp lại",
        "Hi there, who are you?",
        "What can you help me with?",
        "How are you doing today?",
        "Thank you so much!",
        "Goodbye!",
        "Chào buổi sáng Cica",
        "Cậu ơi giúp mình chút được không?",
        "Bạn có phải AI không?",
        "Hihi hay quá cảm ơn cậu",
        "Alo Cica ơi",
        "Okela đã hiểu rồi nha",
    ],
    "out_of_scope": [
        "Giá vàng SJC hôm nay bao nhiêu?",
        "Hôm nay ăn phở hay bún bò ngon hơn?",
        "Thời tiết Hà Nội ngày mai có mưa không?",
        "Dầu gội trị gàu nấm da đầu loại nào tốt?",
        "Tóc bị rụng nhiều nên gội dầu gội gì?",
        "Cách nấu canh chua cá lóc miền Tây?",
        "Tỷ giá USD hôm nay tăng hay giảm?",
        "Đội tuyển Việt Nam tối nay đá mấy giờ?",
        "Code thuật toán sắp xếp nhanh QuickSort bằng Python",
        "Giải phương trình bậc 2 giúp mình",
        "Mua laptop gaming nào dưới 20 triệu?",
        "Uống nước cam ép mỗi ngày có trắng da không?",
        "Ăn bơ có giúp giảm cân nhanh không?",
        "Thuốc đau dạ dày uống trước hay sau ăn?",
        "Bị cảm cúm sốt cao nên uống thuốc gì?",
        "What is the weather in Tokyo tomorrow?",
        "Best anti-dandruff shampoo for itchy scalp?",
        "How do I reverse a linked list in Python?",
        "Bitcoin price prediction for next month",
        "Suggest a good movie to watch tonight",
        "Dau goi chong rung toc nam da dau nao tot?",
        "Du lich Da Lat thang 12 mac gi dep?",
        "Cach pha tra sua tran chau duong den tai nha?",
        "Xe may nao tiet kiem xang nhat hien nay?",
    ],
}


def _perturb_vietnamese(text: str, rng: random.Random) -> list[str]:
    """Generate realistic unaccented/colloquial variants (kept strictly in same split as parent)."""
    variants = [text]
    folded = fold_vietnamese(text)
    if folded != text.lower():
        variants.append(folded)
    # Teencode / casual suffix variant
    casual = folded.replace("khong", "ko").replace("duoc", "dc").replace("dung ", "xai ")
    if casual != folded and rng.random() < 0.75:
        variants.append(casual)
    return list(dict.fromkeys(variants))


def run_intent_training(
    rng: random.Random,
    overrides: dict[str, Any] | None = None,
    *,
    persist_to_disk: bool = True,
) -> dict[str, Any]:
    train_samples: list[tuple[str, str, int]] = []
    val_samples: list[tuple[str, str, int]] = []

    merged_seeds: dict[str, list[str]] = {k: list(v) for k, v in INTENT_SEED_EXAMPLES.items()}
    al_added = 0
    for item in (overrides or {}).get("intent_examples", []):
        lbl = item.get("label")
        q = item.get("query")
        if lbl in merged_seeds and q and q not in merged_seeds[lbl]:
            merged_seeds[lbl].append(q)
            al_added += 1

    for label, texts in merged_seeds.items():
        shuffled = list(texts)
        rng.shuffle(shuffled)
        cut = max(1, int(len(shuffled) * 0.8))
        for t in shuffled[:cut]:
            for v in _perturb_vietnamese(t, rng):
                train_samples.append((v, label, len(detect_actives(v))))
        for t in shuffled[cut:]:
            # Held-out keeps clean original + 1 unaccented variant (zero template overlap with train!)
            val_samples.append((t, label, len(detect_actives(t))))
            f = fold_vietnamese(t)
            if f != t.lower():
                val_samples.append((f, label, len(detect_actives(f))))

    clf = train_intent_classifier(train_samples, max_features=700, epochs=500, lr=0.9, l2=2e-3)
    train_eval = evaluate_intent_classifier(clf, train_samples)
    val_eval = evaluate_intent_classifier(clf, val_samples)

    metrics = {
        "trained_at": dt.date.today().isoformat(),
        "train_n": train_eval["n"],
        "heldout_n": val_eval["n"],
        "active_learning_examples_merged": al_added,
        "train_accuracy": train_eval["accuracy"],
        "train_macro_f1": train_eval["macro_f1"],
        "heldout_accuracy": val_eval["accuracy"],
        "heldout_macro_f1": val_eval["macro_f1"],
        "heldout_per_class": val_eval["per_class"],
    }
    clf.metrics = metrics
    gate_passed = val_eval["macro_f1"] >= 0.85
    saved = False
    if gate_passed and persist_to_disk:
        clf.save(INTENT_WEIGHTS_PATH)
        reset_intent_classifier_cache()
        saved = True

    return {
        "saved": saved,
        "gate_passed": gate_passed,
        "classifier": clf,
        "weights_path": str(INTENT_WEIGHTS_PATH),
        "metrics": metrics,
        "heldout_errors": val_eval["errors"][:10],
    }


def run_rag_ltr_training(
    rng: random.Random,
    overrides: dict[str, Any] | None = None,
    *,
    persist_to_disk: bool = True,
) -> dict[str, Any]:
    rag = get_rag_store()
    sq = load_section_questions()

    # Build grouped dataset from section_questions (grouped by (doc_id, section_key) so held-out tests unseen sections/phrasings)
    grouped: list[tuple[str, list[str]]] = []
    for doc_id, sec_map in sq.items():
        for _, qs in sec_map.items():
            grouped.append((doc_id, list(qs)))

    al_rag_added = 0
    for item in (overrides or {}).get("rag_pairs", []):
        q = item.get("query")
        doc_id = item.get("expected_doc_id")
        if q and doc_id:
            grouped.append((doc_id, [q]))
            al_rag_added += 1

    rng.shuffle(grouped)
    train_pairs: list[tuple[str, str]] = []
    val_pairs: list[tuple[str, str]] = []
    for doc_id, qs in grouped:
        if len(qs) == 1:
            train_pairs.append((qs[0], doc_id))
            continue
        q_copy = list(qs)
        rng.shuffle(q_copy)
        # Put 1 unseen phrasing per section into held-out, rest + unaccented perturbations into train
        val_q = q_copy[0]
        val_pairs.append((val_q, doc_id))
        f_val = fold_vietnamese(val_q)
        if f_val != val_q.lower():
            val_pairs.append((f_val, doc_id))
        for tq in q_copy[1:]:
            train_pairs.append((tq, doc_id))
            f_tq = fold_vietnamese(tq)
            if f_tq != tq.lower():
                train_pairs.append((f_tq, doc_id))

    train_pre = precompute_query_features(rag, train_pairs)
    val_pre = precompute_query_features(rag, val_pairs)

    before_train = evaluate_ltr_weights(train_pre, DEFAULT_LTR_WEIGHTS)
    before_val = evaluate_ltr_weights(val_pre, DEFAULT_LTR_WEIGHTS)

    learned = optimize_ltr_weights(train_pre, init_weights=DEFAULT_LTR_WEIGHTS, rounds=3)
    after_train = evaluate_ltr_weights(train_pre, learned)
    after_val = evaluate_ltr_weights(val_pre, learned)

    # Quality gate: keep learned weights ONLY if held-out MRR & Recall@3 do not regress
    improved_or_equal = (
        after_val["mrr"] >= before_val["mrr"]
        and after_val["recall_at_3"] >= before_val["recall_at_3"]
    )
    chosen = learned if improved_or_equal else DEFAULT_LTR_WEIGHTS
    metrics = {
        "trained_at": dt.date.today().isoformat(),
        "train_n": len(train_pairs),
        "heldout_n": len(val_pairs),
        "active_learning_pairs_merged": al_rag_added,
        "before_train": before_train,
        "after_train": after_train,
        "before_heldout": before_val,
        "after_heldout": after_val,
        "gate_accepted_learned": improved_or_equal,
    }
    if persist_to_disk:
        save_ltr_weights(chosen, metrics, LTR_WEIGHTS_PATH)
        reset_ltr_weights_cache()

    return {
        "weights_path": str(LTR_WEIGHTS_PATH),
        "chosen_weights": chosen.to_dict(),
        "weights_obj": chosen,
        "metrics": metrics,
    }


def run_dupe_svd_benchmark() -> dict[str, Any]:
    """Benchmark Exact TF-IDF vs Hybrid Exact + TruncatedSVD Latent Formulation Dupe Finder on 969 SKUs."""
    t0 = time.perf_counter()
    products = repository.load_seed()
    analyzed = [(p, analyze(p)) for p in products]

    idx_svd = InciDupeIndex(analyzed, svd_dim=48)
    build_s = round(time.perf_counter() - t0, 3)

    # Compare mechanism preservation & cross-derivative retrieval across 60 stratified reference products
    by_cat: dict[str, list[tuple[Any, Any]]] = defaultdict(list)
    for pair in analyzed:
        if pair[1].active_classes:
            by_cat[pair[0].category.value].append(pair)

    sample_targets: list[tuple[Any, Any]] = []
    for cat in sorted(by_cat):
        sample_targets.extend(by_cat[cat][:10])

    # Baseline (exact TF-IDF only, disable latent_vecs temporarily)
    saved_latent = idx_svd.latent_vecs
    mech_hits_before = 0
    mech_total_before = 0
    func_hits_before = 0

    idx_svd.latent_vecs = {}
    for target, ta in sample_targets:
        t_funcs = set(_functional_tags([_norm_inci(x) for x in target.ingredients]))
        dupes = idx_svd.find_dupes(target, top_k=4)
        for dm in dupes:
            mech_total_before += 1
            if set(ta.active_classes) & set(dm.analysis.active_classes):
                mech_hits_before += 1
            c_funcs = set(_functional_tags([_norm_inci(x) for x in dm.product.ingredients]))
            if t_funcs & c_funcs:
                func_hits_before += 1

    # Upgraded (Exact + TruncatedSVD 48-dim Latent Formulation)
    idx_svd.latent_vecs = saved_latent
    mech_hits_after = 0
    mech_total_after = 0
    func_hits_after = 0
    avg_latent_cos: list[float] = []

    for target, ta in sample_targets:
        t_funcs = set(_functional_tags([_norm_inci(x) for x in target.ingredients]))
        dupes = idx_svd.find_dupes(target, top_k=4)
        for dm in dupes:
            mech_total_after += 1
            avg_latent_cos.append(dm.latent_cosine)
            if set(ta.active_classes) & set(dm.analysis.active_classes):
                mech_hits_after += 1
            c_funcs = set(_functional_tags([_norm_inci(x) for x in dm.product.ingredients]))
            if t_funcs & c_funcs:
                func_hits_after += 1

    return {
        "catalog_skus": len(products),
        "svd_dim": idx_svd.svd_dim,
        "index_build_seconds": build_s,
        "evaluated_targets": len(sample_targets),
        "before_exact_only": {
            "mechanism_precision_at_4": round(mech_hits_before / max(1, mech_total_before), 4),
            "functional_family_precision_at_4": round(func_hits_before / max(1, mech_total_before), 4),
        },
        "after_exact_plus_svd": {
            "mechanism_precision_at_4": round(mech_hits_after / max(1, mech_total_after), 4),
            "functional_family_precision_at_4": round(func_hits_after / max(1, mech_total_after), 4),
            "mean_top4_latent_cosine": round(sum(avg_latent_cos) / max(1, len(avg_latent_cos)), 4),
        },
    }


def mine_thumbs_down_feedback(out_path: str) -> dict[str, Any]:
    """Export & auto-diagnose thumbs-down rows from ai_feedback (rating < 0) with PII masking."""
    from app.db import SessionLocal

    try:
        with SessionLocal() as session:
            result = mine_feedback_queue(session, limit=200)
    except Exception as exc:
        return {"mined": 0, "error": str(exc)}

    Path(out_path).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "mined": result["mined"],
        "cluster_counts": result["cluster_counts"],
        "out_path": out_path,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train & evaluate SkinRoutine Phase-2/3 Supervised ML models")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mine-feedback", default="", help="Optional path to export diagnosed thumbs-down feedback JSON")
    args = parser.parse_args(argv)

    rng = random.Random(args.seed)
    overrides = load_active_learning_overrides()

    print("=== 1. SUPERVISED INTENT & OUT-OF-SCOPE CLASSIFIER (Multinomial Softmax) ===")
    intent_res = run_intent_training(rng, overrides=overrides)
    im = intent_res["metrics"]
    print(f"  Train ({im['train_n']})   : Accuracy={im['train_accuracy']*100:.1f}% | Macro-F1={im['train_macro_f1']:.4f} (AL merged={im['active_learning_examples_merged']})")
    print(f"  Held-out ({im['heldout_n']}): Accuracy={im['heldout_accuracy']*100:.1f}% | Macro-F1={im['heldout_macro_f1']:.4f}")
    print(f"  Saved weights -> {intent_res['weights_path']} (saved={intent_res['saved']})")
    if intent_res["heldout_errors"]:
        print(f"  Sample held-out errors ({len(intent_res['heldout_errors'])}):")
        for e in intent_res["heldout_errors"][:5]:
            print(f"    - '{e['text']}' gold={e['gold']} pred={e['pred']} (conf={e['conf']})")

    print("\n=== 2. SUPERVISED HYBRID RAG LEARNING-TO-RANK (Coordinate Ascent) ===")
    ltr_res = run_rag_ltr_training(rng, overrides=overrides)
    lm = ltr_res["metrics"]
    print(f"  Held-out ({lm['heldout_n']} unseen phrasings):")
    print(f"    BEFORE (hand-tuned): R@1={lm['before_heldout']['recall_at_1']:.4f} | R@3={lm['before_heldout']['recall_at_3']:.4f} | MRR={lm['before_heldout']['mrr']:.4f} | NDCG@3={lm['before_heldout']['ndcg_at_3']:.4f}")
    print(f"    AFTER  (LTR)       : R@1={lm['after_heldout']['recall_at_1']:.4f} | R@3={lm['after_heldout']['recall_at_3']:.4f} | MRR={lm['after_heldout']['mrr']:.4f} | NDCG@3={lm['after_heldout']['ndcg_at_3']:.4f}")
    print(f"  Gate accepted learned={lm['gate_accepted_learned']} -> {ltr_res['weights_path']}")

    print("\n=== 3. TRUNCATED-SVD LATENT FORMULATION DUPE FINDER BENCHMARK ===")
    dupe_res = run_dupe_svd_benchmark()
    print(f"  Catalog: {dupe_res['catalog_skus']} SKUs | SVD dim={dupe_res['svd_dim']} | Build={dupe_res['index_build_seconds']}s")
    print(f"  BEFORE (Exact INCI only): Mech P@4={dupe_res['before_exact_only']['mechanism_precision_at_4']:.4f} | FuncFamily P@4={dupe_res['before_exact_only']['functional_family_precision_at_4']:.4f}")
    print(f"  AFTER  (Exact + SVD-48) : Mech P@4={dupe_res['after_exact_plus_svd']['mechanism_precision_at_4']:.4f} | FuncFamily P@4={dupe_res['after_exact_plus_svd']['functional_family_precision_at_4']:.4f} | Mean Latent Cos={dupe_res['after_exact_plus_svd']['mean_top4_latent_cosine']:.4f}")

    if args.mine_feedback:
        print("\n=== 4. FEEDBACK MINING ===")
        print(json.dumps(mine_thumbs_down_feedback(args.mine_feedback), ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
