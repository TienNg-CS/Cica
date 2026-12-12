"""Tests for the AI Skincare Advisor (7-Layer Hybrid RAG + OR-Tools CP-SAT + 407-pair KB + /frames handoff)."""


def _enable_routine_builder(monkeypatch):
    """Turn the paused AI routine builder back on for both the chat flow and the /ai/solve route."""
    from dataclasses import replace

    from app import main as app_main
    from app.ai import service as ai_service

    monkeypatch.setattr(ai_service, "settings", replace(ai_service.settings, ai_routine_builder_enabled=True))
    monkeypatch.setattr(app_main, "settings", replace(app_main.settings, ai_routine_builder_enabled=True))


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
        assert body["frame"] is None
        assert body["routine_card"] is None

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
    # Educational Q&A should hit knowledge_qa with real DOC citations, NOT spawn a routine card!
    for q, expected_doc in [
        ("Phân biệt đẩy mụn Purging với kích ứng Breakout?", "DOC-TRBL-01"),
        ("Tại sao bị mụn nấm Malassezia không được dùng dầu tẩy trang?", "DOC-SCI-03"),
        ("Cetearyl Alcohol có phải cồn khô làm hại da không?", "DOC-INCI-06"),
        ("Bôi kem chống nắng hay bị vón cục ghét trắng phải làm sao?", "DOC-TRBL-07"),
    ]:
        r = client.post("/ai/chat", json={"message": q})
        assert r.status_code == 200
        body = r.json()
        assert body["intent"] == "knowledge_qa", f"Wrong intent for {q}: {body['intent']}"
        assert body["routine_card"] is None
        assert any(expected_doc in c["doc_id"] for c in body["citations"]), f"Missing {expected_doc} in {body['citations']}"

    # Out-of-corpus refusal (anti-hallucination gate)
    r_off = client.post("/ai/chat", json={"message": "Giá vàng SJC hôm nay bao nhiêu và cách nấu phở bò?"})
    assert r_off.status_code == 200
    b_off = r_off.json()
    assert b_off["refusal"] is True
    assert b_off["citations"] == []


def test_ai_chat_product_handoff_and_tham_mun_bugfix(client, monkeypatch):
    from dataclasses import replace
    from app.ai import service as ai_service

    # Branded product audit -> product_handoff to Routine Builder
    r_prod = client.post("/ai/chat", json={"message": "Sữa rửa mặt CeraVe với BHA Paula's Choice dùng chung được không?"})
    assert r_prod.status_code == 200
    assert r_prod.json()["intent"] == "product_handoff"
    assert r_prod.json()["builder_handoff_url"] == "/builder"

    # Default paused state: routine_advisory hands off cleanly to /builder without spawning a routine_card
    r_paused = client.post(
        "/ai/chat",
        json={"message": "Da mình hỗn hợp thiên khô, chữ T dầu 2 má khô, mình muốn mờ thâm mụn với ngân sách 1 triệu"},
    )
    assert r_paused.status_code == 200
    b_paused = r_paused.json()
    assert b_paused["intent"] in ("routine_advisory", "knowledge_qa")
    assert b_paused["routine_card"] is None
    assert b_paused["builder_handoff_url"] == "/builder"

    # When re-enabled via config flag, "mờ thâm mụn" still solves for PIH (#9 / idx=8), NOT acne (#4 / idx=3)!
    monkeypatch.setattr(ai_service, "settings", replace(ai_service.settings, ai_routine_builder_enabled=True))
    r_pih = client.post(
        "/ai/chat",
        json={"message": "Da mình hỗn hợp thiên khô, chữ T dầu 2 má khô, mình muốn mờ thâm mụn với ngân sách 1 triệu"},
    )
    assert r_pih.status_code == 200
    b_pih = r_pih.json()
    assert b_pih["intent"] == "routine_advisory"
    assert b_pih["routine_card"]["eff_goal_idx"] == 8  # #9 Thâm đen/nâu (PIH)
    assert b_pih["frame"] is not None

    fr = client.get(f"/frames/{b_pih['frame']['id']}")
    assert fr.status_code == 200
    assert fr.json()["source"] == "rag-cpsat"


def test_ai_chat_negated_active_not_treated_as_existing(client, monkeypatch):
    from dataclasses import replace
    from app.ai import service as ai_service

    monkeypatch.setattr(ai_service, "settings", replace(ai_service.settings, ai_routine_builder_enabled=True))
    r = client.post(
        "/ai/chat",
        json={"message": "Da mình dầu, muốn trị mụn ẩn, mình đang dùng B5 nhưng dị ứng BHA không dùng được BHA"},
    )
    assert r.status_code == 200
    card = r.json()["routine_card"]
    for steps in card["sessions"].values():
        assert all(s["active_id"] != 7 for s in steps), "Negated BHA (#7) leaked into routine!"
    frame_res = client.get(f"/frames/{r.json()['frame']['id']}")
    assert frame_res.status_code == 200
    assert "bha" in frame_res.json()["profile"]["avoid_actives"]


def test_ai_solve_fungal_acne_and_barrier(client, monkeypatch):
    _enable_routine_builder(monkeypatch)
    r1 = client.post(
        "/ai/solve",
        json={
            "active_goal": 5,
            "skin_type": "combo_oily",
            "weather": "hot_humid",
            "sensitivity": "med",
            "experience": "mid",
            "level": 2,
            "has_fungal_acne": True,
        },
    )
    assert r1.status_code == 200
    assert r1.json()["routine_card"]["fa_lock"] is True

    r2 = client.post(
        "/ai/solve",
        json={
            "active_goal": 10,
            "skin_type": "dry",
            "weather": "ac_office",
            "sensitivity": "high",
            "experience": "mid",
            "level": 2,
            "has_barrier_damage": True,
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["routine_card"]["eff_goal_idx"] == 0
    assert len(d2["routine_card"]["rec_nights"]) == 4


def test_ai_chat_compare_qa_active_qa_and_multiturn_followup(client):
    # 1. Side-by-side active comparison Q&A
    r_cmp = client.post("/ai/chat", json={"message": "So sánh Retinol và Retinal khác nhau chỗ nào?"})
    assert r_cmp.status_code == 200
    b_cmp = r_cmp.json()
    assert b_cmp["intent"] == "compare_qa"
    assert b_cmp["routine_card"] is None
    assert len(b_cmp["interactions"]) == 1
    assert any(c["doc_id"] == "ACT-01" for c in b_cmp["citations"])
    assert any(c["doc_id"] == "ACT-02" for c in b_cmp["citations"])
    assert any("DOC-CMP-13" in c["doc_id"] for c in b_cmp["citations"])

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

    # 4. New KB docs (Sunscreen, Double Cleansing, Acne Troubleshooting, VN Myths)
    for q, expected_doc in [
        ("Cách nhũ hóa dầu tẩy trang để không bị bùng mụn ẩn?", "DOC-CLN-12"),
        ("Bôi kem chống nắng lượng 2 ngón tay và dặm lại khi makeup sao?", "DOC-SUN-11"),
        ("Mỹ phẩm có trị được sẹo rỗ không?", "DOC-ACNE-15"),
        ("Chấm kem đánh răng lên mụn có hết không?", "DOC-MYTH-16"),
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
        assert b["routine_card"] is None

    # 2. Metadata filter & 28-doc coverage check on new deep docs (17..28)
    for q, expected_doc in [
        ("Cấu trúc 3 tầng da và màng Acid Mantle là gì?", "DOC-SCI-17"),
        ("Chăm sóc da sau laser và sau peel clinic thế nào?", "DOC-RTN-27"),
        ("Xử lý dị ứng mỹ phẩm trong 72 giờ và đọc hạn PAO?", "DOC-TRBL-28"),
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


def test_ai_live_catalog_search_routine_picks_and_inci_audit(client, monkeypatch):
    """Verify Cách 3 (Full): Live DB search, Routine step product picks, and Full-INCI review."""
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

    # Cách 2: Routine solve attaches real verified products onto steps + estimated_total_vnd
    _enable_routine_builder(monkeypatch)
    r2 = client.post(
        "/ai/solve",
        json={
            "active_goal": 3,
            "skin_type": "oily",
            "weather": "hot_humid",
            "sensitivity": "med",
            "experience": "new",
            "level": 1,
            "save_frame": True,
        },
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["gate_action"] == "PROCEED"
    am_steps = b2["routine_card"]["sessions"]["AM"]
    assert any(len(step.get("suggested_products", [])) >= 1 for step in am_steps)
    assert b2["routine_card"]["estimated_total_vnd"] > 0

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


def test_ai_solve_is_closed_while_routine_builder_paused(client):
    r = client.post(
        "/ai/solve",
        json={"active_goal": 3, "skin_type": "oily", "weather": "hot_humid", "sensitivity": "med", "experience": "new", "level": 1},
    )
    assert r.status_code == 503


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
        assert all("lip" not in p["id"] and "levres" not in p["id"] and "moi" not in p["id"] for p in face["products"])

        lips = handle_product_query("Gợi ý son dưỡng môi cho môi khô", session, profile=dry_profile)
        assert lips["products"]
        assert parse_product_query("Gợi ý son dưỡng môi", []).wants_lip is True
        assert all(is_lip_care(next(x for x in load_seed() if x.id == p["id"])) for p in lips["products"])

