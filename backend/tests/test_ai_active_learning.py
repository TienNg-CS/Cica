"""Unit & integration tests for Phase-3 Closed-Loop Active Learning & ML Telemetry."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.active_learning import (
    diagnose_feedback_turn,
    get_ml_health_summary,
    load_active_learning_overrides,
    mask_pii,
    mine_feedback_queue,
)
from app.db import AiFeedbackRow, Base, get_session
from app.main import app


def test_mask_pii_redacts_email_and_vn_phone():
    raw = "Liên hệ mình qua test.user+1@gmail.com hoặc số 0912-345-678 nhé"
    masked = mask_pii(raw)
    assert "test.user+1@gmail.com" not in masked
    assert "0912-345-678" not in masked
    assert "[EMAIL]" in masked
    assert "[PHONE]" in masked


def test_diagnose_feedback_turn_identifies_failure_clusters():
    # 1. Hallucinated KB citation
    d1 = diagnose_feedback_turn(
        "Cách phục hồi hàng rào da?",
        "Bạn nên dùng Ceramide [KB-FAKE-999#s1] mỗi tối.",
        reason="inaccurate",
    )
    assert d1["cluster"] == "hallucinated_citation"
    assert "KB-FAKE-999#s1" in d1["invalid_citations"]

    # 2. Refusal false positive on an in-domain active query
    d2 = diagnose_feedback_turn(
        "Niacinamide 5% có hợp da dầu không?",
        "Xin lỗi bạn, câu hỏi này nằm ngoài phạm vi kho kiến thức chăm sóc da.",
        reason="inaccurate",
    )
    assert d2["cluster"] == "refusal_false_positive"

    # 3. Missing source -> retrieval_miss
    d3 = diagnose_feedback_turn(
        "Phân biệt đẩy mụn và kích ứng thế nào?",
        "Đẩy mụn thường ở vùng hay lên mụn cũ.",
        reason="missing_source",
    )
    assert d3["cluster"] == "retrieval_miss"

    # 4. Personalization gap
    d4 = diagnose_feedback_turn(
        "Gợi ý routine cho da mình",
        "Bạn có thể dùng sữa rửa mặt và kem dưỡng cơ bản [KB-RTN-01#s1].",
        reason="not_personalized",
    )
    assert d4["cluster"] == "personalization_gap"


def test_mine_feedback_queue_reads_real_rating_column_masks_and_dedups(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'fb_test.db'}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
        db.add_all(
            [
                AiFeedbackRow(
                    user_message="Retinol dung chung BHA dc ko? gui mail me@example.com",
                    assistant_reply="Xin lỗi bạn, câu hỏi này nằm ngoài phạm vi kho kiến thức chăm sóc da.",
                    rating=-1,
                    reason="inaccurate",
                    comment="Goi 0987654321",
                ),
                AiFeedbackRow(
                    # Duplicate query (accented variant) should be deduplicated
                    user_message="Retinol dùng chung BHA dc ko? gửi mail me@example.com",
                    assistant_reply="Xin lỗi bạn, câu hỏi này nằm ngoài phạm vi kho kiến thức chăm sóc da.",
                    rating=-1,
                    reason="inaccurate",
                ),
                AiFeedbackRow(
                    # Positive vote must NOT be mined by default
                    user_message="Niacinamide là gì?",
                    assistant_reply="Niacinamide là Vitamin B3 [ACT-07].",
                    rating=1,
                    reason=None,
                ),
                AiFeedbackRow(
                    user_message="Cách phục hồi hàng rào da?",
                    assistant_reply="Xem [KB-NONEXISTENT-99].",
                    rating=-1,
                    reason="inaccurate",
                ),
            ]
        )
        db.commit()

        mined = mine_feedback_queue(db)
        assert mined["mined"] == 2
        assert mined["cluster_counts"]["refusal_false_positive"] == 1
        assert mined["cluster_counts"]["hallucinated_citation"] == 1
        for item in mined["items"]:
            assert "me@example.com" not in item["user_message"]
            assert "0987654321" not in (item["comment"] or "")

        health = get_ml_health_summary(session=db)
        assert health["active_learning"]["feedback"]["total"] == 4
        assert health["active_learning"]["feedback"]["thumbs_up"] == 1
        assert health["active_learning"]["feedback"]["thumbs_down"] == 3
        assert health["active_learning"]["feedback"]["satisfaction_rate"] == 0.25


def test_load_active_learning_overrides_validates_schema(tmp_path: Path):
    p = tmp_path / "overrides.json"
    p.write_text(
        json.dumps(
            {
                "version": 1,
                "intent_examples": [
                    {"query": "Cica ơi soi routine giúp mình", "label": "routine_doctor"},
                    {"query": "Bad label row", "label": "not_a_real_intent"},
                ],
                "rag_pairs": [
                    {"query": "Dùng exosome sau vi kim thế nào?", "expected_doc_id": "KB-ACT-06"},
                    {"query": "", "expected_doc_id": "KB-ACT-06"},
                ],
            }
        ),
        encoding="utf-8",
    )
    loaded = load_active_learning_overrides(p)
    assert len(loaded["intent_examples"]) == 1
    assert loaded["intent_examples"][0]["label"] == "routine_doctor"
    assert len(loaded["rag_pairs"]) == 1
    assert loaded["rag_pairs"][0]["expected_doc_id"] == "KB-ACT-06"


def test_ai_ml_health_and_meta_endpoints_expose_phase2_and_phase3_telemetry(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api_health.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    def _override_session():
        with Session() as db:
            yield db

    app.dependency_overrides[get_session] = _override_session
    try:
        client = TestClient(app)
        r_health = client.get("/ai/ml/health")
        assert r_health.status_code == 200
        body = r_health.json()
        assert body["intent_classifier"]["loaded"] is True
        assert (body["intent_classifier"]["heldout_macro_f1"] or 0.0) >= 0.88
        assert body["rag_ltr"]["loaded"] is True
        assert (body["rag_ltr"]["heldout_mrr"] or 0.0) >= 0.95
        assert body["dupe_svd"]["svd_dim"] == 48
        assert "active_learning" in body

        r_meta = client.get("/ai/meta")
        assert r_meta.status_code == 200
        meta = r_meta.json()
        assert "ml_models" in meta
        assert meta["ml_models"]["intent_classifier"]["loaded"] is True
    finally:
        app.dependency_overrides.pop(get_session, None)


def test_live_screenshot_regressions_quiz_profile_chitchat_barrier_and_pick_one():
    from app.ai.service import AiChatRequest, ChatTurn, handle_chat
    from app.db import UserStateRow
    from app.models import Concern, Profile, Sensitivity, SkinType
    from tests.eval_stress_loop import _build_test_session

    db, uid, _ = _build_test_session()
    try:
        prof = Profile(
            skin_type=SkinType.oily,
            sensitivity=Sensitivity.high,
            concerns=[Concern.acne, Concern.pores],
            avoid_fragrance=True,
            budget_vnd=1_000_000,
        )
        # 1. Aspirin/Salicylate allergy + barrier damage question must answer via PubMed RAG, NOT paused routine builder
        r1 = handle_chat(
            AiChatRequest(
                message="Nếu dị ứng Aspirin/Salicylate hoặc da đang đỏ kích ứng do vỡ hàng rào thì dùng gì cậu",
                profile=prof,
            ),
            db,
        )
        assert r1.intent == "knowledge_qa"
        assert r1.refusal is False
        assert any(c.doc_id.startswith("KB-TRBL-01") for c in r1.citations)

        # 2. Repeated-letter greeting 'Alloo' must route to chitchat, never refusal
        r2 = handle_chat(AiChatRequest(message="Alloo", profile=prof), db)
        assert r2.intent == "chitchat"
        assert r2.refusal is False

        # 3. Signed-in user with Skin Quiz saved in DB UserStateRow (even when request.profile=None)
        st = db.get(UserStateRow, uid)
        if st is None:
            db.add(UserStateRow(user_id=uid, profile=prof.model_dump(mode="json")))
        else:
            st.profile = prof.model_dump(mode="json")
        db.commit()

        r3 = handle_chat(AiChatRequest(message="Tìm cho srm hợp cho da tớ", profile=None), db, user_id=uid)
        assert r3.intent == "product_handoff"
        assert len(r3.products) >= 1
        assert "Skin Quiz" in r3.reply

        # 4. Follow-up narrowing to 1 single best product must carry over cleanser + Skin Quiz and return 1 top pick
        r4 = handle_chat(
            AiChatRequest(
                message="Tìm 1 sản phẩm hợp nhất thì sao cậu",
                history=[
                    ChatTurn(role="user", text="Tìm cho srm hợp cho da tớ"),
                    ChatTurn(role="assistant", text=r3.reply),
                ],
                profile=None,
            ),
            db,
            user_id=uid,
        )
        assert r4.intent == "product_handoff"
        assert r4.refusal is False
        assert len(r4.products) == 1
    finally:
        db.close()
