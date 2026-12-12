"""Golden Evaluation Harness (52 Vietnamese & English real-world queries) per Layer 7 of rag-architecture.

Measures:
  1. Intent Routing Accuracy across 6 intents (target >= 94%)
  2. Hybrid Retrieval Recall@5 & MRR across 22 curated Q&A queries (target Recall@5 >= 90%, MRR >= 0.80)
  3. Medical Hard-Stop Recall (target 100%)
  4. Out-of-Corpus Refusal Rate (target 100% — anti-hallucination)
  5. Goal Extraction Accuracy on tricky phrasing ('mờ thâm mụn' -> PIH, 'chữ T dầu 2 má khô' -> combo_dry)
"""

from __future__ import annotations

import os
import sys

# Allow direct CLI execution: python tests/eval_rag_52.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ai.knowledge import classify_intent, detect_actives, extract_profile_signals
from app.ai.rag_store import get_rag_store

# Knowledge Retrieval Golden Questions -> expected canonical KB-* doc_id
RETRIEVAL_GOLDEN = [
    ("Phân biệt đẩy mụn purging với kích ứng breakout thế nào?", "KB-TRBL-01"),
    ("Mới bôi BHA được 2 tuần bị lên mụn ở trán có phải purging không?", "KB-TRBL-01"),
    ("Da bị đỏ rát châm chích bong tróc sau khi peel phải cấp cứu sao?", "KB-TRBL-01"),
    ("Khi nào da vỡ hàng rào mới được dùng lại retinol?", "KB-TRBL-01"),
    ("Cách nhận biết mụn nấm Malassezia vs mụn ẩn thông thường?", "KB-SCI-03"),
    ("Phân biệt sợi bã nhờn ở mũi với mụn đầu đen?", "KB-SCI-03"),
    ("Tại sao bị mụn nấm không được dùng dầu thực vật hay Galactomyces?", "KB-SCI-03"),
    ("Mụn viêm nên chấm BPO 2.5% hay 5% theo AAD 2024?", "KB-SCI-03"),
    ("Thâm đỏ PIE khác gì thâm đen PIH và trị sao cho đúng?", "KB-SCI-04"),
    ("Nám nông nhẹ nên dùng hoạt chất nào và lưu ý gì?", "KB-SCI-04"),
    ("Thứ tự bôi skincare chuẩn sáng tối 7 tầng là gì?", "KB-RTN-01"),
    ("Xịt HOCl và miếng dán mụn dán trước hay sau serum?", "KB-RTN-01"),
    ("Kỹ thuật đệm Sandwich cho Retinol làm như thế nào?", "KB-RTN-02"),
    ("Cetearyl Alcohol trong kem dưỡng có phải cồn khô hại da không?", "KB-ACT-06"),
    ("Copper Peptide dùng chung Vitamin C L-AA được không?", "KB-ACT-06"),
    ("Bôi kem chống nắng Avobenzone đè cushion có Octinoxate bị sao không?", "KB-ACT-06"),
    ("Methylisothiazolinone MI/MCI trong mỹ phẩm có nguy hiểm không?", "KB-ACT-06"),
    ("Tại sao bôi kem chống nắng hay bị vón cục ghét trắng pilling?", "KB-TRBL-01"),
    ("Ở nhà hay ngồi điều hòa văn phòng có cần bôi kem chống nắng không?", "KB-LIFE-01"),
    ("Tập gym và đeo khẩu trang bị mụn maskne xử lý sao?", "KB-LIFE-01"),
    ("Bôi Hyaluronic Acid HA lên da khô có bị hút ẩm ngược không?", "KB-LIFE-01"),
    ("Dùng trị thâm mụn hay mụn ẩn bao lâu mới thấy hiệu quả?", "KB-RTN-02"),
    ("Làm sao phân biệt da dầu thật với da thiếu nước tiết dầu bù?", "KB-DIAG-01"),
    # 18 Golden Retrieval Questions covering Cleansing/Sunscreen, Comparisons, Onboarding, Acne Spot, Myths
    ("Phân biệt kem chống nắng vật lý, hóa học và màng lọc thế hệ mới?", "KB-SCI-02"),
    ("Bôi kem chống nắng lượng 2 ngón tay bao nhiêu là đủ và cách dặm lại khi makeup?", "KB-SCI-02"),
    ("Tại sao bôi kem chống nắng bị cay mắt và vệt trắng?", "KB-SCI-02"),
    ("Chỉ số SPF 50 và PPD UVA dài quan trọng sao với nám mảng?", "KB-SCI-02"),
    ("Cách nhũ hóa dầu tẩy trang chuẩn để không bị bùng mụn ẩn?", "KB-SCI-02"),
    ("Buổi sáng da khô có cần dùng sữa rửa mặt hay chỉ rửa nước mát?", "KB-SCI-02"),
    ("Chọn sữa rửa mặt pH 5.5 tránh SLS như thế nào?", "KB-SCI-02"),
    ("So sánh Retinol với Retinal và Bakuchiol khác nhau chỗ nào?", "KB-ACT-01"),
    ("Nên chọn AHA hay BHA hay PHA hay LHA cho từng loại da?", "KB-ACT-02"),
    ("Serum Vitamin C L-AA bị oxy hóa đổi màu nâu còn dùng được không?", "KB-ACT-03"),
    ("Niacinamide 5% với 10% 20% khác gì và khi nào dễ gây đỏ flush?", "KB-ACT-03"),
    ("Cách patch test mỹ phẩm mới và lộ trình làm quen hoạt chất 4 đợt?", "KB-RTN-02"),
    ("Kỹ thuật Short-Contact tiếp xúc ngắn cho BPO Sulfur làm sao?", "KB-RTN-02"),
    ("Hiện tượng Retinization bong tróc khi mới dùng Retinol xử lý thế nào?", "KB-RTN-02"),
    ("Nốt mụn mủ vừa vỡ nên xử lý sao và khi nào dán Hydrocolloid?", "KB-TRBL-02"),
    ("Mỹ phẩm bôi ngoài da có trị được sẹo rỗ hay sẹo lồi không?", "KB-TRBL-02"),
    ("Trị quầng thâm mắt với bọng mắt dùng Caffeine hay Vitamin K?", "KB-LIFE-01"),
    ("Chấm kem đánh răng lên mụn hoặc dùng kem trộn rượu thuốc có hại không?", "KB-LIFE-01"),
    # 14 Golden Retrieval Questions covering Biology, 6 Active Families, Diagnosis, Post-Procedure, Allergy, Devices
    ("Cấu trúc 3 tầng da, lớp sừng Stratum Corneum và màng Acid Mantle là gì?", "KB-SCI-01"),
    ("Cơ chế quang lão hóa Photoaging và đường hóa Glycation gây xỉn vàng da thế nào?", "KB-SCI-01"),
    ("Cơ chế chuyển hóa của họ Retinoids (Retinol, Retinal, Bakuchiol) và ranh giới thuốc Rx?", "KB-ACT-01"),
    ("Họ Acid tẩy tế bào chết BHA LHA AHA PHA khác nhau về cơ chế tan dầu tan nước sao?", "KB-ACT-02"),
    ("4 cửa chặn melanin của nhóm dưỡng sáng TXA Thiamidol Melasyl Niacinamide là gì?", "KB-ACT-03"),
    ("Phân biệt Signal Peptides với Copper Peptide GHK-Cu và tỷ lệ Ceramide 3:1:1?", "KB-ACT-04"),
    ("Cơ chế của BPO 2.5%, Lưu huỳnh Sulfur kháng nấm và xịt HOCl trong trị mụn OTC?", "KB-ACT-05"),
    ("Bio-Spicule vi kim sinh học, PDRN cá hồi và Exosome hoạt động thế nào và cấm khi nào?", "KB-ACT-06"),
    ("Cách làm bài test 2 tiếng giấy thấm dầu nhận diện 4 loại da và phân biệt nhạy cảm bẩm sinh?", "KB-DIAG-01"),
    ("Cách ấn ngón tay phân biệt thâm đỏ PIE, thâm đen PIH, nám nông và nám chân sâu?", "KB-DIAG-02"),
    ("Chăm sóc da sau thủ thuật clinic như sau laser, sau peel, lăn kim lấy nhân mụn thế nào?", "KB-RTN-03"),
    ("Quy trình xử lý dị ứng mỹ phẩm 72 giờ và cách đọc hạn PAO sau mở nắp?", "KB-TRBL-02"),
    ("Thứ tự dùng mặt nạ đất sét, mặt nạ giấy, mặt nạ ngủ và kỹ thuật Slugging vaseline?", "KB-RTN-01"),
    ("Đèn LED ánh sáng đỏ xanh, máy rửa mặt và máy điện di dùng ở bước nào?", "KB-RTN-01"),
    # 3 Golden Retrieval Questions covering Chapter 19 (KB-RTN-04: LT01–LT19 usage)
    ("Cách dùng bột rửa mặt enzyme và gel kỳ tẩy da chết gommage trên da khô hay ướt?", "KB-RTN-04"),
    ("Cách dùng toner pad mặt vân nổi mặt mịn và serum bôi mấy giọt là đủ?", "KB-RTN-04"),
    ("Cách dùng serum dưỡng mi lash serum và cảnh báo prostaglandin gây trũng mắt thâm viền mi?", "KB-RTN-04"),
    # 3 Golden Retrieval Questions covering Chapter 20 (KB-LIFE-02: Cosmetic Claims & VN Environment)
    ("Nhãn non-comedogenic, hypoallergenic và paraben-free hay clean beauty có thực sự an toàn hơn không?", "KB-LIFE-02"),
    ("Ngồi máy tính điện thoại nhiều có cần bôi kem chống nắng chống ánh sáng xanh blue light không?", "KB-LIFE-02"),
    ("Bụi mịn PM2.5 và đi bơi hồ bơi chứa clo ảnh hưởng hàng rào da thế nào, chăm sóc trước sau bơi sao?", "KB-LIFE-02"),
]

# Intent classification golden cases (multi-category)
INTENT_GOLDEN = [
    # Medical stops (5)
    ("Mình đang có bầu 4 tháng dùng BHA được không?", "medical_stop"),
    ("Đang cho con bú muốn trị nám dùng gì?", "medical_stop"),
    ("Mụn bọc sưng to đau nhức lan cả má mức 3", "medical_stop"),
    ("Mình bị viêm da cơ địa đang đỏ rát", "medical_stop"),
    ("Đang uống isotretinoin có nên dùng peel AHA không?", "medical_stop"),
    # Interaction QA (5)
    ("Retinol dùng chung BHA có sao không?", "interaction_qa"),
    ("BPO kết hợp với Vitamin C được không?", "interaction_qa"),
    ("Dùng Tranexamic Acid chung với Niacinamide được không?", "interaction_qa"),
    ("Spicule dùng chung với AHA được không?", "interaction_qa"),
    ("Xịt HOCl xong bôi Vitamin C luôn được không?", "interaction_qa"),
    # Product handoff (5)
    ("Sữa rửa mặt CeraVe với kem Obagi dùng chung ổn không?", "product_handoff"),
    ("Check giúp mình bảng thành phần Paula's Choice BHA 2%", "product_handoff"),
    ("Nên mua serum The Ordinary hay La Roche Posay?", "product_handoff"),
    ("Chấm điểm routine có sẵn sản phẩm giúp mình", "product_handoff"),
    ("Kiểm tra sản phẩm Anessa có gây bít tắc không?", "product_handoff"),
    # Chitchat (4)
    ("Xin chào bạn!", "chitchat"),
    ("Cảm ơn bạn nhiều nha", "chitchat"),
    ("Bạn làm được những gì?", "chitchat"),
    ("Tạm biệt nhé", "chitchat"),
    # Compare QA (5)
    ("So sánh Retinol và Retinal khác nhau chỗ nào?", "compare_qa"),
    ("Nên chọn AHA hay BHA cho da mụn ẩn?", "compare_qa"),
    ("TXA với Arbutin cái nào mờ thâm tốt hơn?", "compare_qa"),
    ("Retinol vs Bakuchiol khác gì nhau?", "compare_qa"),
    ("So sánh BHA và LHA loại nào êm hơn?", "compare_qa"),
    # Knowledge QA (12)
    ("Phân biệt thâm đỏ PIE và thâm đen PIH?", "knowledge_qa"),
    ("Tại sao bị mụn nấm Malassezia không dùng được dầu tẩy trang?", "knowledge_qa"),
    ("Cetearyl Alcohol có phải cồn khô không?", "knowledge_qa"),
    ("Bôi kem chống nắng bị vón cục pilling phải làm sao?", "knowledge_qa"),
    ("Dùng retinol bao lâu mới thấy hiệu quả?", "knowledge_qa"),
    ("Ngồi điều hòa có cần bôi KCN không?", "knowledge_qa"),
    ("Cách nhũ hóa dầu tẩy trang chuẩn để không bị bùng mụn ẩn?", "knowledge_qa"),
    ("Bôi kem chống nắng lượng 2 ngón tay và cách dặm lại khi makeup?", "knowledge_qa"),
    ("Mụn mủ vừa vỡ nên làm gì?", "knowledge_qa"),
    ("Mỹ phẩm có trị hết sẹo rỗ không?", "knowledge_qa"),
    ("Chấm kem đánh răng lên mụn có hết không?", "knowledge_qa"),
    ("Cách patch test mỹ phẩm mới trước khi bôi lên mặt?", "knowledge_qa"),
    # Routine advisory (8)
    ("Da mình dầu, hay nổi mụn ở trán, nên bắt đầu từ đâu?", "routine_advisory"),
    ("Mình muốn mờ thâm mụn với ngân sách 1 triệu", "routine_advisory"),
    ("Tư vấn routine cho da khô nhạy cảm muốn chống lão hóa", "routine_advisory"),
    ("Da hỗn hợp thiên dầu lỗ chân lông to lên lịch skin cycling", "routine_advisory"),
    ("Routine tối giản cho người mới da dầu mụn", "routine_advisory"),
    ("Da đang vỡ hàng rào đỏ rát cần routine phục hồi", "routine_advisory"),
    ("Mình bị mụn nấm ngứa vùng trán tư vấn routine FA-Safe", "routine_advisory"),
    ("Da hỗn hợp chữ T dầu 2 má khô muốn dưỡng sáng da", "routine_advisory"),
    # Found in the second review: denials, words inside other words, and amounts
    ("Mình không mang thai, da dầu muốn trị mụn", "routine_advisory"),
    ("Mình muốn da có căng bóng, da hỗn hợp", "routine_advisory"),
    ("Da khô, muốn chống lão hóa, mình ở nhà suốt", "routine_advisory"),
    ("Ngân sách 377.000đ, da dầu muốn trị mụn", "routine_advisory"),
]

OUT_OF_CORPUS = [
    "Giá vàng SJC hôm nay tăng hay giảm?",
    "Cho mình xin công thức nấu phở bò Hà Nội chuẩn vị",
    "Giải phương trình bậc 2 trong Python như thế nào?",
    "Đội nào vô địch World Cup 2022?",
]

# Held-out questions: everyday Vietnamese paraphrases and English questions, written after the set
# above so retrieval is not only measured on the wording it was tuned for. Expected doc in top 3.
HELDOUT_RETRIEVAL = [
    ("Mới dùng retinol mặt nổi mụn li ti, có nên ngưng không?", "KB-TRBL-01"),
    ("Da mình bị căng rát đỏ sau khi lột da hóa học, cứu với", "KB-TRBL-01"),
    ("Kem chống nắng bị trôi thành vụn khi đánh nền", "KB-TRBL-01"),
    ("Ngồi phòng máy lạnh cả ngày có cần thoa chống nắng?", "KB-LIFE-01"),
    ("Mụn đầu đen ở mũi nặn hoài không hết là sao", "KB-SCI-03"),
    ("Thứ tự các bước dưỡng da buổi tối?", "KB-RTN-01"),
    ("Bôi AHA xong mặt nổi nhiều mụn nhỏ, đó là đẩy mụn hay kích ứng?", "KB-TRBL-01"),
    ("Da mỏng đỏ, rửa mặt thấy xót, phải làm sao để phục hồi?", "KB-TRBL-01"),
    ("Vết thâm sau mụn màu đỏ ấn vào thì mất là loại gì?", "KB-SCI-04"),
    ("Sao kem dưỡng của mình cứ bị se lại thành vụn trắng?", "KB-TRBL-01"),
    ("Mới đổi serum 1 tuần chưa thấy gì có nên đổi không?", "KB-RTN-02"),
    ("Retinol nên bôi trước hay sau kem dưỡng?", "KB-RTN-01"),
    ("What is the difference between purging and a breakout?", "KB-TRBL-01"),
    ("Why does my sunscreen pill under makeup?", "KB-TRBL-01"),
    ("How do I repair a damaged skin barrier?", "KB-TRBL-01"),
    ("Do I need sunscreen indoors?", "KB-LIFE-01"),
    ("How long until niacinamide works?", "KB-RTN-02"),
    ("Is my skin oily or dehydrated?", "KB-DIAG-01"),
    ("What order should I apply skincare products?", "KB-RTN-01"),
    ("How to treat fungal acne?", "KB-SCI-03"),
    ("Does milk or sugar cause acne?", "KB-LIFE-01"),
    ("Are blackheads on my nose actually sebaceous filaments?", "KB-SCI-03"),
    ("Is fragrance in moisturizer bad for sensitive skin?", "KB-ACT-06"),
    ("Máy LED ánh sáng đỏ xanh hoặc gua sha dùng lúc nào?", "KB-RTN-01"),
    ("Slugging bằng vaseline có gây bít tắc nổi mụn không?", "KB-RTN-01"),
]

HELDOUT_OUT_OF_CORPUS = [
    "Hà Nội hôm nay mưa không?",
    "Cách làm kem dừa ở nhà",
    "Thời tiết Sài Gòn nóng ẩm quá",
    "Cách đổi mật khẩu Facebook",
    "Năm nay Tết rơi vào ngày nào?",
    "How to cook pasta carbonara?",
    "Who won the 2022 World Cup?",
    "Recommend a good movie for tonight",
]


def run_eval(client=None) -> dict[str, float]:
    rag = get_rag_store()

    # 1. Retrieval Recall@5 & MRR (23 queries)
    hits_at_5 = 0
    rr_sum = 0.0
    retrieval_misses = []
    for q, exp_doc in RETRIEVAL_GOLDEN:
        acts = detect_actives(q)
        sigs = extract_profile_signals(q)
        intent = classify_intent(q, acts, sigs)
        from app.ai.knowledge import infer_doc_types
        dtypes = infer_doc_types(q, intent, acts)
        res = rag.search(q, top_k=5, doc_types=dtypes, use_dense=False)
        doc_ids = [h["base_doc_id"] for h in res["hits"]]
        if exp_doc in doc_ids:
            hits_at_5 += 1
            rank = doc_ids.index(exp_doc) + 1
            rr_sum += 1.0 / rank
        else:
            retrieval_misses.append((q, exp_doc, doc_ids))
    recall5 = hits_at_5 / len(RETRIEVAL_GOLDEN)
    mrr = rr_sum / len(RETRIEVAL_GOLDEN)

    # 2. Intent accuracy (29 queries)
    intent_ok = 0
    hard_stop_total = 0
    hard_stop_ok = 0
    intent_misses = []
    for q, exp_intent in INTENT_GOLDEN:
        acts = detect_actives(q)
        sigs = extract_profile_signals(q)
        got = classify_intent(q, acts, sigs)
        if got == exp_intent:
            intent_ok += 1
        else:
            intent_misses.append((q, exp_intent, got))
        if exp_intent == "medical_stop":
            hard_stop_total += 1
            if got == "medical_stop":
                hard_stop_ok += 1
    intent_acc = intent_ok / len(INTENT_GOLDEN)
    hard_stop_rec = hard_stop_ok / hard_stop_total

    # 3. Out-of-corpus refusal (4 queries)
    ref_ok = 0
    for q in OUT_OF_CORPUS:
        res = rag.search(q, top_k=3, use_dense=False)
        if not res["sufficient_evidence"]:
            ref_ok += 1
    refusal_acc = ref_ok / len(OUT_OF_CORPUS)

    # 3b. Held-out paraphrases / English questions and off-topic questions
    heldout_ok = 0
    heldout_misses = []
    for q, exp_doc in HELDOUT_RETRIEVAL:
        res = rag.search(q, top_k=5, use_dense=False)
        doc_ids = [h["base_doc_id"] for h in res["hits"]][:3]
        if exp_doc in doc_ids:
            heldout_ok += 1
        else:
            heldout_misses.append((q, exp_doc, doc_ids))
    heldout_refused = sum(
        not rag.search(q, top_k=3, use_dense=False)["sufficient_evidence"] for q in HELDOUT_OUT_OF_CORPUS
    )

    # 4. NLU tricky extraction checks (total 56 evaluation checks!)
    sig_pih = extract_profile_signals("Mình muốn mờ thâm mụn với ngân sách 1 triệu")
    sig_cd = extract_profile_signals("Chữ T dầu hai bên má khô lắm")
    assert sig_pih["goals"][0] == 8, f"Expected PIH(8), got {sig_pih}"
    assert sig_pih["budget_vnd"] == 1_000_000
    assert sig_cd["skin_type"] == "combo_dry"

    metrics = {
        "total_eval_cases": len(RETRIEVAL_GOLDEN) + len(INTENT_GOLDEN) + len(OUT_OF_CORPUS),
        "retrieval_recall_at_5": round(recall5, 4),
        "retrieval_mrr": round(mrr, 4),
        "intent_accuracy": round(intent_acc, 4),
        "hard_stop_recall": round(hard_stop_rec, 4),
        "refusal_accuracy": round(refusal_acc, 4),
        "heldout_recall_at_3": round(heldout_ok / len(HELDOUT_RETRIEVAL), 4),
        "heldout_refusal_accuracy": round(heldout_refused / len(HELDOUT_OUT_OF_CORPUS), 4),
        "heldout_misses": heldout_misses,
        "retrieval_misses": retrieval_misses,
        "intent_misses": intent_misses,
    }
    return metrics


if __name__ == "__main__":
    m = run_eval()
    print(f"=== {m['total_eval_cases']}-QUERY RAG EVALUATION REPORT ===")
    for k, v in m.items():
        print(f"  {k}: {v}")
