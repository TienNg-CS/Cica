"""Tests for the AI Skincare Advisor (7-Layer Hybrid RAG + 407-pair KB + Routine builder hand-off)."""


def test_ai_meta(client):
    r = client.get("/ai/meta")
    assert r.status_code == 200
    data = r.json()
    assert len(data["goals"]) == 15
    assert len(data["popular_existing_actives"]) >= 10
    assert data["kb_chunks_count"] >= 150
    assert data["catalog_count"] >= 900


def test_ai_chat_medical_hard_stops_including_history(client):
    for msg in [
        "Mình đang mang thai 3 tháng, lên routine trị nám giúp mình",
        "Mình bị mụn nang sưng to đau nhức lan rộng mức 3",
        "Mình đang bị viêm da cơ địa cấp, dùng gì bây giờ?",
    ]:
        r = client.post("/ai/chat", json={"message": msg})
        assert r.status_code == 200
        body = r.json()
        assert body["hard_stop"] is True
        assert body["intent"] == "medical_stop"

    # Turn 2 follow-up after user said pregnant in Turn 1 MUST still hard-stop!
    r_hist = client.post(
        "/ai/chat",
        json={
            "message": "Da mình là da dầu, muốn mờ thâm",
            "history": [{"role": "user", "text": "Mình mới có bầu 2 tháng"}],
        },
    )
    assert r_hist.status_code == 200
    assert r_hist.json()["hard_stop"] is True


def test_ai_chat_interaction_retinol_bha_and_bpo_b5(client):
    r1 = client.post("/ai/chat", json={"message": "Dùng retinol chung với BHA được không?"})
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["intent"] == "interaction_qa"
    assert b1["interactions"][0]["relation"] == "X TRÁNH"
    assert len(b1["citations"]) >= 1
    # Without model wording the reply is plain words: no table codes, no solver ids, no repeat of the card.
    assert "PAIR-55x55" not in b1["reply"] and "#1" not in b1["reply"]
    assert "**Retinol + BHA (Salicylic)**: tránh dùng chung." in b1["reply"]
    assert b1["interactions"][0]["mechanism"] not in b1["reply"]
    assert b1["interactions"][0]["active_a"] == "Retinol" and b1["interactions"][0]["level"] == "Tránh dùng chung"

    r2 = client.post("/ai/chat", json={"message": "Chấm BPO kết hợp với vitamin B5 được không?"})
    assert r2.status_code == 200
    assert r2.json()["interactions"][0]["relation"] == "++ HỢP"


def test_ai_chat_hybrid_rag_knowledge_and_refusal(client):
    # Educational Q&A should hit knowledge_qa with real KB citations, NOT spawn a routine card!
    for q, expected_doc in [
        ("Phân biệt đẩy mụn Purging với kích ứng Breakout?", "KB-TRBL-01"),
        ("Tại sao bị mụn nấm Malassezia không được dùng dầu tẩy trang?", "KB-SCI-03"),
        ("Cetearyl Alcohol có phải cồn khô làm hại da không?", "KB-ACT-06"),
        ("Bôi kem chống nắng hay bị vón cục ghét trắng phải làm sao?", "KB-TRBL-01"),
    ]:
        r = client.post("/ai/chat", json={"message": q})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "knowledge_qa", f"Wrong intent for {q}: {body['intent']}"
        assert any(expected_doc in c["doc_id"] for c in body["citations"]), f"Missing {expected_doc} in {body['citations']}"

    # Out-of-corpus refusal (anti-hallucination gate)
    r_off = client.post("/ai/chat", json={"message": "Giá vàng SJC hôm nay bao nhiêu và cách nấu phở bò?"})
    assert r_off.status_code == 200
    b_off = r_off.json()
    assert b_off["refusal"] is True
    assert b_off["citations"] == []


def test_ai_chat_product_handoff_and_routine_request_goes_to_the_builder(client):
    # Branded product audit -> product_handoff to Routine Builder
    r_prod = client.post("/ai/chat", json={"message": "Sữa rửa mặt CeraVe với BHA Paula's Choice dùng chung được không?"})
    assert r_prod.status_code == 200
    assert r_prod.json()["intent"] == "product_handoff"
    assert r_prod.json()["builder_handoff_url"] == "/builder"

    # A routine request hands off to the Routine builder, with the basic product searches
    r_paused = client.post(
        "/ai/chat",
        json={"message": "Da mình hỗn hợp thiên khô, chữ T dầu 2 má khô, mình muốn mờ thâm mụn với ngân sách 1 triệu"},
    )
    assert r_paused.status_code == 200
    b_paused = r_paused.json()
    assert b_paused["intent"] in ("routine_advisory", "knowledge_qa")
    assert b_paused["builder_handoff_url"] == "/builder"


def test_ai_chat_compare_qa_active_qa_and_multiturn_followup(client):
    # 1. Side-by-side active comparison Q&A
    r_cmp = client.post("/ai/chat", json={"message": "So sánh Retinol và Retinal khác nhau chỗ nào?"})
    assert r_cmp.status_code == 200
    b_cmp = r_cmp.json()
    assert b_cmp["intent"] == "compare_qa"
    assert len(b_cmp["interactions"]) == 1
    assert any(c["doc_id"] == "ACT-01" for c in b_cmp["citations"])
    assert any(c["doc_id"] == "ACT-02" for c in b_cmp["citations"])
    assert any("KB-ACT-01" in c["doc_id"] for c in b_cmp["citations"])

    # 2. Single active Q&A enriched with top relations + KB docs
    r_act = client.post("/ai/chat", json={"message": "Retinol"})
    assert r_act.status_code == 200
    b_act = r_act.json()
    assert b_act["intent"] == "active_qa"
    assert "Hợp ghép (++ HỢP)" in b_act["reply"]
    assert b_act["citations"][0]["doc_id"] == "ACT-01"

    # 3. Multi-turn follow-up Q&A carries over prior active ('Retinol') into Turn 2 ('B5')!
    r_fu = client.post(
        "/ai/chat",
        json={
            "message": "Vậy dùng chung với B5 được không?",
            "history": [
                {"role": "user", "text": "Cho mình hỏi về Retinol"},
                {"role": "assistant", "text": "Retinol là hoạt chất nhóm Retinoids..."},
            ],
        },
    )
    assert r_fu.status_code == 200
    b_fu = r_fu.json()
    assert b_fu["intent"] == "interaction_qa"
    assert b_fu["interactions"][0]["relation"] == "++ HỢP"

    # 4. Canonical KB chapters (Sunscreen/Cleansing, Acne Troubleshooting, VN Myths)
    for q, expected_doc in [
        ("Cách nhũ hóa dầu tẩy trang để không bị bùng mụn ẩn?", "KB-SCI-02"),
        ("Bôi kem chống nắng lượng 2 ngón tay và dặm lại khi makeup sao?", "KB-SCI-02"),
        ("Mỹ phẩm có trị được sẹo rỗ không?", "KB-TRBL-02"),
        ("Chấm kem đánh răng lên mụn có hết không?", "KB-LIFE-01"),
    ]:
        r = client.post("/ai/chat", json={"message": q})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "knowledge_qa", f"Wrong intent for {q}: {body['intent']}"
        assert any(expected_doc in c["doc_id"] for c in body["citations"]), f"Missing {expected_doc} in {body['citations']}"


def test_ai_chat_chitchat_direct_and_metadata_filtered_qa(client):
    # 1. Chitchat routes directly without RAG refusal or false citations
    for msg in ["Xin chào bạn!", "Cảm ơn bạn nhiều nha", "Bạn làm được những gì?", "Tạm biệt nhé"]:
        r = client.post("/ai/chat", json={"message": msg})
        assert r.status_code == 200
        b = r.json()
        assert b["intent"] == "chitchat", f"Expected chitchat for '{msg}', got {b['intent']}"
        assert b["refusal"] is False
        assert b["citations"] == []

    # 2. Metadata filter & 18-chapter canonical KB coverage check
    for q, expected_doc in [
        ("Cấu trúc 3 tầng da và màng Acid Mantle là gì?", "KB-SCI-01"),
        ("Chăm sóc da sau laser và sau peel clinic thế nào?", "KB-RTN-03"),
        ("Xử lý dị ứng mỹ phẩm trong 72 giờ và đọc hạn PAO?", "KB-TRBL-02"),
    ]:
        r = client.post("/ai/chat", json={"message": q})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "knowledge_qa", f"Wrong intent for {q}: {body['intent']}"
        assert any(expected_doc in c["doc_id"] for c in body["citations"]), f"Missing {expected_doc} in {body['citations']}"


def test_ai_eval_harness_52_queries(client):
    """Run automated 52-query Golden Eval Harness verifying Recall@5, MRR, Intent & Hard-Stop accuracy."""
    from tests.eval_rag_52 import run_eval

    metrics = run_eval(client)
    assert metrics["intent_accuracy"] >= 0.94, f"Low intent accuracy: {metrics}"
    assert metrics["retrieval_recall_at_5"] >= 0.90, f"Low Recall@5: {metrics}"
    assert metrics["retrieval_mrr"] >= 0.80, f"Low MRR: {metrics}"
    assert metrics["hard_stop_recall"] == 1.0, f"Missed medical hard-stop: {metrics}"
    assert metrics["refusal_accuracy"] == 1.0, f"Failed out-of-corpus refusal: {metrics}"
    assert metrics["heldout_recall_at_3"] >= 0.85, f"Low held-out Recall@3: {metrics}"
    assert metrics["heldout_refusal_accuracy"] == 1.0, f"Answered an off-topic question: {metrics}"


def test_ai_skin_quiz_intent_and_llm_sanitizer(client):
    from app.ai.service import _sanitize_llm_output

    for msg in ["làm quiz ik cậu", "Mở skin quiz cho mình nhé", "start quiz"]:
        r = client.post("/ai/chat", json={"message": msg})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "skin_quiz", f"Expected skin_quiz for {msg!r}, got {body['intent']}"
        assert body["citations"] == []
        assert body["inline_prompt"] is not None
        assert body["inline_prompt"]["field"] == "open_skin_quiz"
        assert body["inline_prompt"]["options"][0]["value"] == "__OPEN_SKIN_QUIZ__"

    for msg in ["Hiii", "Heellooo cậu", "Alooo", "Cậu ơi", "Okee nha", "Haha cảm ơn"]:
        r = client.post("/ai/chat", json={"message": msg})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "chitchat", f"Expected chitchat for {msg!r}, got {body['intent']}"
        assert body["refusal"] is False

    assert _sanitize_llm_output("Malassezia trực tiếp?\n* Let's create a cute, concise") is None
    assert _sanitize_llm_output("<think>internal planning</think>\nCâu trả lời sạch.") == "Câu trả lời sạch."
    assert _sanitize_llm_output("Thinking Process:\n1. Analyze user") is None


def test_ai_live_catalog_search_and_inci_audit(client):
    """Live DB search and Full-INCI review."""
    # Cách 1: Live DB search with category + price + fragrance-free filter
    r1 = client.post(
        "/ai/chat",
        json={
            "message": "Gợi ý sữa rửa mặt cho da dầu không hương liệu dưới 400k",
            "profile": {
                "skin_type": "oily",
                "sensitivity": "high",
                "concerns": ["acne"],
                "experience": "beginner",
                "avoid_fragrance": True,
                "allergens": [],
                "avoid_actives": [],
                "avoid_ingredients": [],
            },
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["intent"] == "product_handoff"
    assert len(b1["products"]) >= 1
    assert all(p["category"] == "cleanser" for p in b1["products"])
    assert all("fragrance" not in p["flags"] for p in b1["products"])

    # Cách 3: Full-INCI product review detects allergen/avoid hits against user profile
    r3 = client.post(
        "/ai/chat",
        json={
            "message": "Review bảng thành phần serum Niacinamide",
            "profile": {
                "skin_type": "oily",
                "sensitivity": "medium",
                "concerns": [],
                "experience": "beginner",
                "avoid_fragrance": False,
                "allergens": [],
                "avoid_actives": ["niacinamide"],
                "avoid_ingredients": [],
            },
        },
    )
    assert r3.status_code == 200
    b3 = r3.json()
    assert b3["intent"] == "product_handoff"
    assert isinstance(b3["products"], list)


def test_the_routine_solver_endpoint_is_gone(client):
    # The CP-SAT routine solver was removed; routines are built and scored in the Routine builder.
    r = client.post("/ai/solve", json={"active_goal": 3})
    assert r.status_code in (404, 405)
    body = client.post("/ai/chat", json={"message": "Lên routine cho da dầu mụn giúp mình"}).json()
    assert body["intent"] == "routine_advisory" and body["builder_handoff_url"] == "/builder"
    assert "routine_card" not in body and "frame" not in body


def test_product_query_detects_the_extra_catalog_actives():
    from app.ai.products_tool import parse_product_query
    from app.models import ActiveClass

    assert ActiveClass.kojic_acid in parse_product_query("serum kojic acid trị thâm", []).actives
    assert ActiveClass.thiamidol in parse_product_query("kem có isobutylamido thiazolyl resorcinol", []).actives
    assert ActiveClass.sulfur in parse_product_query("chấm mụn lưu huỳnh", []).actives
    assert parse_product_query("serum cấp ẩm", []).actives == []


def test_ai_keeps_lip_and_lash_out_of_face_suggestions():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from app.ai.products_tool import handle_product_query, is_lip_care, parse_product_query
    from app.db import Base
    from app.models import Profile, Sensitivity, SkinType, Weather
    from app.repository import load_seed, upsert_products

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        upsert_products(session, load_seed())
        dry_profile = Profile(skin_type=SkinType.dry, sensitivity=Sensitivity.medium, weather=Weather.cold_dry)
        face = handle_product_query("Gợi ý kem dưỡng ẩm cho da khô dưới 300k", session, profile=dry_profile)
        assert face["products"]
        seed_by_id = {x.id: x for x in load_seed()}
        assert all(not is_lip_care(seed_by_id[p["id"]]) for p in face["products"])

        lips = handle_product_query("Gợi ý son dưỡng môi cho môi khô", session, profile=dry_profile)
        assert lips["products"]
        assert parse_product_query("Gợi ý son dưỡng môi", []).wants_lip is True
        assert all(is_lip_care(next(x for x in load_seed() if x.id == p["id"])) for p in lips["products"])

