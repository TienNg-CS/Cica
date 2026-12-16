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

        # 5. Enzyme product search includes explicit INCI status in grounded reply/facts
        r5 = handle_chat(AiChatRequest(message="Gợi ý sản phẩm chứa Enzyme sinh học", profile=prof), db)
        assert r5.intent == "product_handoff"
        assert len(r5.products) >= 1
        assert "INCI" in r5.reply

        # 6. Category-less 'Tìm 1 sản phẩm hợp với da tớ nhất' & 'Tìm giúp tớ 1 sản phẩm hợp với da ik cậu'
        r6 = handle_chat(AiChatRequest(message="Tìm 1 sản phẩm hợp với da tớ nhất lúc này ik cậu", profile=prof), db)
        assert r6.intent == "product_handoff"
        assert r6.refusal is False
        assert len(r6.products) == 1

        r6b = handle_chat(AiChatRequest(message="Tìm giúp tớ 1 sản phẩm hợp với da ik cậu", profile=prof), db)
        assert r6b.intent == "product_handoff"
        assert r6b.refusal is False
        assert len(r6b.products) == 1

        # 7. Offer acceptance '1 sản phẩm á cậu' narrows cleanly to 1 product
        r7 = handle_chat(
            AiChatRequest(
                message="1 sản phẩm á cậu",
                history=[
                    ChatTurn(role="user", text="Tìm 1 sản phẩm hợp với da tớ nhất lúc này ik cậu"),
                    ChatTurn(role="assistant", text="Bạn muốn mình gợi ý sản phẩm cụ thể trong ngân sách ~2 triệu không?"),
                ],
                profile=prof,
            ),
            db,
        )
        assert r7.intent == "product_handoff"
        assert r7.refusal is False
        assert len(r7.products) == 1

        # 8. Hot/humid climate skincare question ('Thời tiết nóng ẩm thì cần làm gì cậu') answers from KB, never refuses
        r8 = handle_chat(AiChatRequest(message="Thời tiết nóng ẩm thì cần làm gì cậu", profile=prof), db)
        assert r8.intent == "knowledge_qa"
        assert r8.refusal is False
        assert len(r8.citations) >= 1

        # 9. Active-substitution question ('Nếu không dùng BHA thì dùng gì cậu') must NOT hit paused routine builder
        r9 = handle_chat(AiChatRequest(message="Nếu không dùng BHA thì dùng gì cậu", profile=prof), db)
        assert r9.intent != "routine_advisory"
        assert r9.refusal is False

        # 10. Pure emoticon ':))))' must route to friendly chitchat, never refusal
        r10 = handle_chat(AiChatRequest(message=":))))", profile=prof), db)
        assert r10.intent == "chitchat"
        assert r10.refusal is False

        # 11. Makeup/routine typo ('make up có ảnh hưởng gì routien hong cậu') must retrieve KB, never refuse
        r11 = handle_chat(AiChatRequest(message="make up có ảnh hưởng gì routien hong cậu", profile=prof), db)
        assert r11.intent == "knowledge_qa"
        assert r11.refusal is False
        assert len(r11.citations) >= 1

        # 12. Makeup remover query with makeup ('nếu có make nên dùng tẩy trang nào') prioritizes cleansing oil/balm over micellar water
        r12 = handle_chat(AiChatRequest(message="nếu có make nên dùng tẩy trang nào", profile=prof), db)
        assert r12.intent == "product_handoff"
        assert len(r12.products) >= 1
        top_name = r12.products[0].name.lower()
        assert any(k in top_name for k in ("oil", "balm", "dầu", "sáp")), f"Expected oil/balm top pick, got {r12.products[0].name}"

        # 13. Routine-frame handoff no longer mentions paused/disabled notice
        r13 = handle_chat(AiChatRequest(message="Lên khung routine cho da dầu mụn", profile=prof), db)
        assert "tạm đóng" not in r13.reply.lower()

        # 14. Enzyme product query prioritizes dedicated enzyme exfoliants/powder washes over spot gels
        assert all("spot" not in p.name.lower() for p in r5.products)
        assert any(k in r5.products[0].name.lower() for k in ("peeling", "enzyme", "powder"))

        # 15. Branded cleanser lookup works for both exact ('bibala') and 1-edit typo ('bibola')
        r15a = handle_chat(AiChatRequest(message="Cậu biết sửa rửa mặt bibola hong", profile=prof), db)
        assert r15a.intent == "product_handoff"
        assert any(p.brand == "Bibala" for p in r15a.products)

        r15b = handle_chat(AiChatRequest(message="Sửa rửa mặt của bibala á cậu", profile=prof), db)
        assert r15b.intent == "product_handoff"
        assert any(p.brand == "Bibala" for p in r15b.products)

        # 16. Catalog overview query ('Kho sản phẩm của chúng ta có gì cậu') returns real category breakdown, not Routine Builder handoff
        r16 = handle_chat(AiChatRequest(message="Kho sản phẩm của chúng ta có gì cậu", profile=prof), db)
        assert r16.intent == "product_handoff"
        assert "Full INCI" in r16.reply
        assert "chấm điểm toàn bộ routine" not in r16.reply.lower()

        # 17. Inflammatory acne question ending in 'cậu' ('Da bị mụn viêm thì làm gì cậu') must answer with AAD 2024 protocol, not Routine Builder handoff
        r17 = handle_chat(AiChatRequest(message="Da bị mụn viêm thì làm gì cậu", profile=prof), db)
        assert r17.intent == "knowledge_qa"
        assert r17.refusal is False
        assert any(c.doc_id.startswith("KB-SCI-03") for c in r17.citations)

        # 18. Dynamic 298-brand catalog routing: 'Candid có retinol không' & 'Revision Retinol xài tốt không'
        r18a = handle_chat(AiChatRequest(message="Candid có retinol không", profile=prof), db)
        assert r18a.intent == "product_handoff"
        assert any(p.brand == "Candid" and "retinol" in p.name.lower() for p in r18a.products)

        r18b = handle_chat(AiChatRequest(message="Revision Retinol xài tốt không", profile=prof), db)
        assert r18b.intent == "product_handoff"
        assert any(p.brand == "Revision Skincare" for p in r18b.products)

        # 19. Colloquial color nickname ('Cậu biết chai Obagi vàng hong') puts Daily Hydro-Drops (Serum Hạt Vàng) #1 even with avoid_fragrance=True
        r19 = handle_chat(AiChatRequest(message="Cậu biết chai Obagi vàng hong", profile=prof), db)
        assert r19.intent == "product_handoff"
        assert len(r19.products) >= 1
        assert "hydro-drops" in r19.products[0].name.lower() or "hạt vàng" in r19.products[0].name.lower()
    finally:
        db.close()


def test_active_learning_admin_api_llm_judge_db_persistence_and_hot_reload(tmp_path: Path, monkeypatch):
    from dataclasses import replace
    import httpx
    from app import main as main_mod
    from app.ai import active_learning as al, ml_intent, ml_rag_ltr
    from app.config import settings
    from app.db import AiActiveLearningOverrideRow, AiMlArtifactRow

    engine = create_engine(
        f"sqlite:///{tmp_path / 'al_api.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
        db.add(
            AiFeedbackRow(
                user_message="Bôi kem chống nắng bị vón cục thì sửa thế nào?",
                assistant_reply="Hiện mình chưa có tài liệu đối chiếu.",
                rating=-1,
                reason="missing_source",
            )
        )
        db.commit()

    def _override_session():
        with Session() as db:
            yield db

    def _patch_settings(**kw):
        new_s = replace(settings, **kw)
        monkeypatch.setattr(main_mod, "settings", new_s)
        monkeypatch.setattr(al, "settings", new_s)

    app.dependency_overrides[get_session] = _override_session
    try:
        client = TestClient(app)

        # 1. Disabled when AI_ML_ADMIN_KEY is empty -> 503
        _patch_settings(ai_ml_admin_key="")
        assert client.get("/ai/ml/queue").status_code == 503

        # 2. Enabled -> wrong key 403, valid key 200
        _patch_settings(ai_ml_admin_key="secret-test-key")
        assert client.get("/ai/ml/queue", headers={"X-Admin-Key": "wrong"}).status_code == 403

        r_q = client.get("/ai/ml/queue", headers={"X-Admin-Key": "secret-test-key"})
        assert r_q.status_code == 200
        q_data = r_q.json()
        assert q_data["mined"] == 1
        # Verify rrf_score fix (previously read non-existent 'score' -> 0.0)
        assert q_data["items"][0]["diagnosis"]["top_rag_score"] > 0.0

        # 3. Manual override validation (422 on invalid target, 200 on valid)
        r_bad = client.post(
            "/ai/ml/overrides",
            headers={"X-Admin-Key": "secret-test-key"},
            json={"kind": "rag_pair", "query": "test", "target": "KB-NONEXISTENT-99"},
        )
        assert r_bad.status_code == 422

        r_ok = client.post(
            "/ai/ml/overrides",
            headers={"X-Admin-Key": "secret-test-key"},
            json={"kind": "intent_example", "query": "Cica chấm điểm routine giúp mình", "target": "routine_doctor"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["override"]["status"] == "created"

        # 4. Auto-retrain with mocked OpenRouter LLM-as-a-Judge -> DB artifacts + hot-reload
        _patch_settings(ai_ml_admin_key="secret-test-key", openrouter_api_key="sk-or-test-key")

        def mock_judge_http(request: httpx.Request) -> httpx.Response:
            payload = {
                "accept": True,
                "confidence": 0.94,
                "intent_label": "knowledge_qa",
                "expected_doc_id": "KB-TRBL-01",
                "reason": "Clear pilling troubleshooting query",
            }
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

        with Session() as db:
            res = al.run_active_learning_retrain(
                db,
                auto_judge=True,
                min_confidence=0.85,
                client=httpx.Client(transport=httpx.MockTransport(mock_judge_http)),
            )
            assert res["status"] == "completed"
            assert res["judged_count"] == 1
            assert res["accepted_new_overrides"] == 2
            assert res["total_intent_overrides"] >= 2
            assert res["total_rag_overrides"] >= 1
            assert res["intent"]["gate_passed"] is True
            assert res["rag_ltr"]["gate_accepted_learned"] is True
            assert res["hot_reloaded"] == {"ml_intent": True, "ml_rag_ltr": True}

            # Verify persistence in DB tables
            assert db.query(AiActiveLearningOverrideRow).count() >= 3
            assert db.get(AiMlArtifactRow, "ml_intent") is not None
            assert db.get(AiMlArtifactRow, "ml_rag_ltr") is not None

            # Verify startup hydration restores models from DB after simulated restart
            ml_intent.reset_intent_classifier_cache()
            ml_rag_ltr.reset_ltr_weights_cache()
            hydrated = al.hydrate_ml_artifacts_from_db(db)
            assert hydrated == {"ml_intent": True, "ml_rag_ltr": True}
            assert ml_intent.get_intent_classifier() is not None
            assert ml_rag_ltr.get_runtime_ltr_metrics().get("active_learning_pairs_merged", 0) >= 1
    finally:
        ml_intent.reset_intent_classifier_cache()
        ml_rag_ltr.reset_ltr_weights_cache()
        app.dependency_overrides.pop(get_session, None)
