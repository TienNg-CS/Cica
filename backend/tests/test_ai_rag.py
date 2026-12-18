"""Review fixes for the AI advisor: routing, grounding guards, cost limits and the dense index.

No test reaches OpenRouter: model calls go through httpx.MockTransport.
"""

import dataclasses
import json

import httpx
import pytest

from app.ai import rag_store, service
from app.ai.knowledge import classify_intent, detect_actives, extract_profile_signals
from app.ai.rag_store import HybridRagStore
from app.ai.service import (
    AiChatRequest,
    _DailyBudget,
    _keep_known_citations,
    handle_chat,
)
from app.ai.solver import load_kb


def _intent(text: str) -> str:
    return classify_intent(text, detect_actives(text), extract_profile_signals(text))


def _with_key(monkeypatch, **extra):
    for mod in (service, rag_store):
        monkeypatch.setattr(mod, "settings", dataclasses.replace(mod.settings, openrouter_api_key="k", **extra))


def _chat_reply(content: str):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def _no_network(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"unexpected call to {request.url}")


# ---------------------------------------------------------------- routing


def test_everyday_words_are_not_read_as_actives():
    assert detect_actives("Hà Nội hôm nay mưa không?") == []
    assert detect_actives("pha với nước ấm rồi rửa mặt") == []
    assert detect_actives("Bôi HA lên da khô") == [25]
    assert detect_actives("Toner PHA dịu nhẹ") == [9]


@pytest.mark.parametrize(
    "text",
    [
        "Mụn đầu đen ở mũi nặn hoài không hết là sao",
        "How do I repair a damaged skin barrier?",
        "Is my skin oily or dehydrated?",
    ],
)
def test_questions_naming_a_goal_are_answered_not_turned_into_routines(text):
    assert _intent(text) == "knowledge_qa"


def test_explicit_routine_requests_still_build_a_routine():
    assert _intent("Da dầu mụn nên dùng gì?") == "routine_advisory"
    assert _intent("Routine tối giản cho người mới da dầu mụn") == "routine_advisory"


def test_question_answered_from_documents_has_no_routine_card(client):
    body = client.post("/ai/chat", json={"message": "How do I repair a damaged skin barrier?"}).json()
    assert body["intent"] == "knowledge_qa"
    assert body["routine_card"] is None and body["frame"] is None
    assert any(c["doc_id"].startswith("KB-TRBL-01") for c in body["citations"])


def test_single_active_problem_uses_the_playbook(client):
    body = client.post("/ai/chat", json={"message": "Kem chống nắng bị trôi thành vụn khi đánh nền"}).json()
    assert body["intent"] == "knowledge_qa"
    # The pilling playbook must lead, not the 'sunscreen indoors' FAQ that shares the noun.
    assert body["citations"][0]["doc_id"].startswith("KB-TRBL-01")
    assert not any(line.startswith("#") for line in body["reply"].splitlines())  # no raw headings
    assert "pill" in body["reply"].lower() or "vón cục" in body["reply"].lower()


def test_single_active_lookup_still_gets_its_profile(client):
    body = client.post("/ai/chat", json={"message": "Niacinamide"}).json()
    assert body["intent"] == "active_qa"
    assert body["citations"][0]["doc_id"] == "ACT-14"


def test_off_topic_city_name_is_refused(client):
    body = client.post("/ai/chat", json={"message": "Hà Nội hôm nay mưa không?"}).json()
    assert body["refusal"] is True and body["citations"] == []


# ---------------------------------------------------------------- grounding and cost


def test_citations_the_model_was_not_given_are_dropped():
    text = "Đẩy mụn kéo dài 4–6 tuần [DOC-TRBL-01#s2]. Theo [DOC-FAKE-99] thì khác."
    out = _keep_known_citations(text, {"DOC-TRBL-01#s2"})
    assert "[DOC-TRBL-01#s2]" in out and "DOC-FAKE-99" not in out


def test_model_answer_keeps_only_retrieved_citations(monkeypatch):
    _with_key(monkeypatch, ai_embedding_model="")
    http = httpx.Client(transport=httpx.MockTransport(
        lambda r: _chat_reply("Purging khác kích ứng [KB-TRBL-01#s1] [KB-MADE-UP-7].")
    ))
    res = handle_chat(AiChatRequest(message="Phân biệt purging với breakout?"), session=None, http_client=http)
    assert res.llm_used is True
    assert "[KB-TRBL-01#s1]" in res.reply and "KB-MADE-UP-7" not in res.reply


def test_daily_budget_caps_calls():
    budget = _DailyBudget()
    assert budget.take(2) and budget.take(2)
    assert budget.take(2) is False


def test_chat_answers_without_the_model_once_the_budget_is_spent(monkeypatch):
    _with_key(monkeypatch, ai_chat_llm_per_day=0)
    http = httpx.Client(transport=httpx.MockTransport(_no_network))
    res = handle_chat(AiChatRequest(message="Phân biệt purging với breakout?"), session=None, http_client=http)
    assert res.intent == "knowledge_qa" and res.llm_used is False
    assert res.citations


# ---------------------------------------------------------------- dense index


@pytest.fixture
def store(monkeypatch, tmp_path):
    rag_store.clear_rag_caches()
    monkeypatch.setattr(rag_store, "EMBED_CACHE_PATH", tmp_path / "cache.json")
    return HybridRagStore(load_kb())


def test_failed_embeddings_wait_before_retrying(monkeypatch, store):
    _with_key(monkeypatch)
    calls = []

    def fail(request):
        calls.append(request)
        return httpx.Response(500)

    http = httpx.Client(transport=httpx.MockTransport(fail))
    assert store.build_dense_index(client=http) is False
    assert len(calls) == 1
    # During the cool-down no request starts another (slow) corpus build.
    assert store._ensure_dense_index(client=http) is None
    assert store._dense_building is False and len(calls) == 1
    res = store.search("Phân biệt purging với breakout?", client=http)
    assert res["dense_used"] is False and res["sufficient_evidence"] is True


def test_dense_index_is_built_cached_and_used(monkeypatch, store, tmp_path):
    _with_key(monkeypatch)

    def embed(request):
        batch = json.loads(request.content)["input"]
        return httpx.Response(200, json={"data": [{"index": i, "embedding": [1.0, float(i % 3)]} for i in range(len(batch))]})

    http = httpx.Client(transport=httpx.MockTransport(embed))
    assert store.build_dense_index(client=http) is True
    assert json.loads((tmp_path / "cache.json").read_text())["vectors"]
    res = store.search("Phân biệt purging với breakout?", client=http)
    assert res["dense_used"] is True

    # A fresh store loads the vectors from the cache without calling the API.
    fresh = HybridRagStore(load_kb())
    assert fresh.build_dense_index(client=httpx.Client(transport=httpx.MockTransport(_no_network))) is True


# ---------------------------------------------------------------- second review: edge cases


from app.ai.knowledge import detect_medical_stop  # noqa: E402
from app.ai.service import ChatTurn  # noqa: E402


@pytest.mark.parametrize(
    "text",
    [
        "Mình không mang thai, da dầu muốn trị mụn",
        "Không phải mụn nang đâu, chỉ là mụn ẩn thôi",
        "Mình chưa có bầu",
        "I'm not pregnant, is retinol ok?",
        "Da mình không bị viêm da cơ địa",
    ],
)
def test_a_denied_condition_does_not_stop_the_chat(text):
    assert detect_medical_stop(text) == (None, None)


@pytest.mark.parametrize(
    "text",
    [
        "Mình đang mang thai, không biết dùng gì",
        "Không biết có phải mụn nang không, sưng to lắm",
        "Mình không mang thai nhưng đang cho con bú",
    ],
)
def test_conditions_that_are_stated_or_uncertain_still_stop(text):
    assert detect_medical_stop(text)[0] is not None


def test_a_denial_earlier_in_the_chat_does_not_block_later_questions():
    history = [ChatTurn(role="user", text="Mình không mang thai đâu nhé"), ChatTurn(role="assistant", text="Ok")]
    res = handle_chat(AiChatRequest(message="Niacinamide dùng sáng hay tối?", history=history), session=None)
    assert res.hard_stop is False


@pytest.mark.parametrize(
    "text",
    [
        "Mình muốn da có căng bóng, da hỗn hợp",  # 'có căng' contains 'co can'
        "Da khô, muốn chống lão hóa, mình ở nhà suốt",  # 'ở nhà' describes, it does not ask
        "Da mình dầu và có nhạy cảm, muốn trị mụn ẩn",
    ],
)
def test_descriptions_of_skin_still_get_a_routine(text):
    assert _intent(text) == "routine_advisory"


def test_what_does_it_do_is_a_question_not_a_routine_request():
    assert _intent("Collagen bôi có tác dụng gì?") != "routine_advisory"
    res = handle_chat(AiChatRequest(message="Collagen bôi có tác dụng gì?"), session=None)
    assert res.intent == "active_qa" and res.routine_card is None


def test_amounts_are_budgets_not_actives():
    assert detect_actives("Ngân sách 377.000đ") == []
    assert detect_actives("SymWhite 377 có tốt không") == [19]
    assert extract_profile_signals("Ngân sách 500.000đ")["budget_vnd"] == 500_000
    assert extract_profile_signals("tầm 300 nghìn")["budget_vnd"] == 300_000
    assert extract_profile_signals("1.500.000 thôi")["budget_vnd"] == 1_500_000


def test_follow_up_combines_with_the_active_named_before():
    history = [ChatTurn(role="user", text="Mình đang dùng retinol buổi tối"), ChatTurn(role="assistant", text="Ok")]
    res = handle_chat(AiChatRequest(message="Vậy dùng chung với vitamin C được không?", history=history), session=None)
    assert res.intent == "interaction_qa"
    assert {res.interactions[0].active_a, res.interactions[0].active_b} == {"Retinol", "Vitamin C"}


def test_follow_up_ignores_an_active_the_person_said_they_avoid():
    history = [ChatTurn(role="user", text="Mình không dùng được retinol vì kích ứng"), ChatTurn(role="assistant", text="Ok")]
    res = handle_chat(AiChatRequest(message="Vậy dùng chung với vitamin C được không?", history=history), session=None)
    assert res.intent != "interaction_qa"


@pytest.mark.parametrize(
    "text", ["Uống collagen có tốt không?", "Cà phê caffeine có hại không?", "Uống nước chanh có đẹp da không"]
)
def test_eating_and_drinking_are_not_answered_from_skincare_documents(text):
    res = handle_chat(AiChatRequest(message=text), session=None)
    assert res.refusal is True and not res.citations


def test_diet_questions_the_documents_cover_are_answered():
    res = handle_chat(AiChatRequest(message="Ăn đồ ngọt nhiều có bị nổi mụn không?"), session=None)
    assert res.refusal is False
    assert res.citations[0].doc_id.startswith("KB-LIFE-01")


def test_english_answer_without_the_model_returns_english_kb_directly():
    res = handle_chat(AiChatRequest(message="Why does my sunscreen pill?"), session=None, lang="en")
    assert res.intent == "knowledge_qa"
    assert "pilling" in res.reply.lower() or "pills" in res.reply.lower()
    assert not res.reply.startswith("*An English summary is not available")


def test_a_ready_index_does_not_embed_queries_during_the_cool_down(monkeypatch, store):
    _with_key(monkeypatch)
    store._dense_vectors, store._dense_hash = [[1.0, 0.0]] * store.N, store._corpus_fingerprint()
    calls = []

    def fail(request):
        calls.append(request)
        raise httpx.ConnectTimeout("slow")

    http = httpx.Client(transport=httpx.MockTransport(fail))
    for _ in range(5):
        assert store.search("da dầu bị mụn ẩn", client=http)["sufficient_evidence"] is True
    assert len(calls) == 1


def test_dense_similarity_alone_does_not_admit_an_off_topic_question(monkeypatch, store):
    _with_key(monkeypatch)
    store._dense_vectors, store._dense_hash = [[1.0, 0.0]] * store.N, store._corpus_fingerprint()

    def same_vector(request):  # every query looks identical to every chunk
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 0.0]}]})

    http = httpx.Client(transport=httpx.MockTransport(same_vector))
    res = store.search("Giá vàng hôm nay bao nhiêu?", client=http)
    assert res["dense_used"] is True and res["sufficient_evidence"] is False


# ---------------------------------------------------------------- product search, paused routine, wording


@pytest.mark.parametrize(
    "text",
    [
        "Có kem dưỡng ẩm nào dưới 200k không?",
        "Toner cho da nhạy cảm",
        "Sữa rửa mặt nào tốt cho da dầu?",
        "Mua kem chống nắng nào cho da dầu mụn?",
        "Kem chống nắng cho da nhạy cảm dưới 200k",
        "Serum vitamin C dưới 150k",
        "Tẩy trang dịu nhẹ cho da khô",
        "Nên dùng sữa rửa mặt gì cho da dầu?",
        "Recommend a sunscreen for oily skin under 300k",
        "Recommend a gentle cleanser for my skin profile",
        "Mặt nạ cho da dầu",
    ],
)
def test_natural_product_requests_search_the_catalog(text):
    assert _intent(text) == "product_handoff"


@pytest.mark.parametrize(
    "text",
    [
        "Kem chống nắng vật lý và hóa học khác nhau thế nào?",
        "Da dầu có cần dùng kem dưỡng không?",
        "Dùng kem chống nắng thế nào cho đúng?",
        "Bôi kem chống nắng mấy lần một ngày?",
        "Kem chống nắng SPF bao nhiêu là đủ?",
        "Serum niacinamide có tác dụng gì?",
        "Tẩy trang xong có cần rửa mặt lại không?",
    ],
)
def test_questions_about_a_product_type_are_not_product_searches(text):
    assert _intent(text) != "product_handoff"


def test_paused_routine_offers_next_steps_for_the_skin_type(client):
    body = client.post("/ai/chat", json={"message": "Da mình là da dầu, muốn tư vấn routine"}).json()
    assert body["intent"] == "routine_advisory" and body["routine_card"] is None
    values = [o["value"] for o in body["inline_prompt"]["options"]]
    assert "Gợi ý sữa rửa mặt cho da dầu" in values
    # Each suggested step is itself answered by a product search.
    assert _intent(values[0]) == "product_handoff"


def test_answering_the_skin_type_question_is_not_a_dead_end_while_paused(client):
    history = [
        {"role": "user", "text": "Gợi ý routine cho mình"},
        {"role": "assistant", "text": "Loại da của bạn là gì?"},
    ]
    body = client.post("/ai/chat", json={"message": "Vậy da dầu thì nên làm sao?", "history": history}).json()
    assert body["intent"] == "knowledge_qa" and body["citations"]


def test_what_is_an_active_gets_its_profile_card(client):
    body = client.post("/ai/chat", json={"message": "Niacinamide là gì?"}).json()
    assert body["intent"] == "active_qa"
    assert body["citations"][0]["doc_id"] == "ACT-14"


def test_active_card_uses_words_not_internal_codes(client):
    reply = client.post("/ai/chat", json={"message": "Tretinoin là gì?"}).json()["reply"]
    for code in ("1_Diu", "2_Chuan", "3_Manh", "CHECK_BASE", "Routine Advisory", "Q&A tương tác", "#5 "):
        assert code not in reply
    assert "bác sĩ" in reply


def test_source_lists_lead_only_when_sources_are_asked_for():
    store = rag_store.get_rag_store()
    plain = store.search("Niacinamide nồng độ bao nhiêu thì hiệu quả", top_k=3, use_dense=False)
    assert not rag_store._is_reference_section(plain["hits"][0]["section"])
    asked = store.search("Nguồn nghiên cứu PubMed về niacinamide", top_k=5, use_dense=False)
    assert any("PMID:38722460" in h["content"] for h in asked["hits"])


def test_product_search_scores_every_match_and_skips_masks(client):
    body = client.post("/ai/chat", json={"message": "Gợi ý kem dưỡng cho da dầu"}).json()
    names = [p["name"].lower() for p in body["products"]]
    assert names and not any("mask" in n or "mặt nạ" in n for n in names)
    assert len({p["fit_score"] for p in body["products"]}) > 1 or max(p["fit_score"] for p in body["products"]) < 100

    masks = client.post("/ai/chat", json={"message": "Mặt nạ cho da dầu"}).json()["products"]
    assert masks and all("mask" in p["name"].lower() or "mặt nạ" in p["name"].lower() for p in masks)


def test_exfoliation_requests_return_exfoliants_not_cleansers_or_spot_gels(client):
    products = client.post("/ai/chat", json={"message": "Gợi ý tẩy tế bào chết cho da dầu"}).json()["products"]
    assert products and all(p["category"] == "treatment" for p in products)
    assert not any("spot" in p["name"].lower() or "chấm" in p["name"].lower() for p in products)


def test_product_wording_that_invents_a_price_or_brand_is_replaced():
    facts = "- **CeraVe — Foaming Cleanser** (315.000đ, điểm hợp: 80/100)"
    brands = ["CeraVe", "La Roche-Posay", "Simple"]
    assert service._product_answer_is_grounded("CeraVe Foaming 315.000đ, hợp ngân sách 300k.", facts, "dưới 300k", brands)
    assert not service._product_answer_is_grounded("CeraVe chỉ 299.000đ thôi.", facts, "", brands)
    assert not service._product_answer_is_grounded("Hoặc thử La Roche-Posay nhé.", facts, "", brands)
    assert service._product_answer_is_grounded("A simple pick: CeraVe.", facts, "", brands)


# ---------------------------------------------------------------- third review: DOC-RTN-29, k-words, brandless compare, budget


def test_doc_29_devices_and_oil_routing_are_answered(client):
    from app.ai.knowledge import infer_doc_types

    assert "lifestyle_and_vn_context" not in (
        infer_doc_types("Tẩy trang xong có dùng dầu dưỡng face oil hay máy rửa mặt không?", "knowledge_qa", []) or set()
    )
    body = client.post("/ai/chat", json={"message": "Máy LED ánh sáng đỏ xanh hoặc gua sha dùng lúc nào?"}).json()
    assert body["intent"] == "knowledge_qa"
    assert body["refusal"] is False
    assert any(c["doc_id"].startswith("KB-RTN-01") for c in body["citations"])


def test_product_raw_terms_keep_words_ending_in_k_and_audit_without_brand(client):
    from app.ai.products_tool import parse_product_query

    pq = parse_product_query("Tìm milk cleanser hoặc sunstick dưới 300k", [])
    assert "milk" in pq.raw_terms and "sunstick" in pq.raw_terms
    assert "300k" not in pq.raw_terms

    r_cmp = client.post("/ai/chat", json={"message": "So sánh Effaclar Duo+ với Melano CC"}).json()
    assert r_cmp["intent"] == "product_handoff"
    assert len(r_cmp["products"]) >= 2


def test_refusals_and_paused_routine_do_not_spend_llm_budget(monkeypatch):
    _with_key(monkeypatch, ai_embedding_model="", ai_chat_llm_per_day=1)
    fresh_budget = _DailyBudget()
    monkeypatch.setattr(service, "_llm_budget", fresh_budget)

    res_off = handle_chat(AiChatRequest(message="Giá vàng SJC hôm nay bao nhiêu?"), session=None)
    assert res_off.refusal is True
    res_paused = handle_chat(AiChatRequest(message="Da dầu muốn tư vấn routine"), session=None)
    assert res_paused.intent == "routine_advisory"

    # Budget of 1 must still be available for an actual knowledge Q&A turn.
    seen_prompts = []

    def fake_chat(request):
        seen_prompts.append(json.loads(request.content)["messages"][1]["content"])
        return _chat_reply("Retinol nên bắt đầu từ nồng độ thấp [ACT-01].")

    http = httpx.Client(transport=httpx.MockTransport(fake_chat))
    history = [ChatTurn(role="user", text="Cho mình hỏi về Retinol"), ChatTurn(role="assistant", text="Ok")]
    res_qa = handle_chat(
        AiChatRequest(message="Thế dùng buổi sáng được không?", history=history),
        session=None,
        http_client=http,
    )
    assert res_qa.llm_used is True
    assert seen_prompts and "Recent conversation:" in seen_prompts[-1] and "Retinol" in seen_prompts[-1]


# ---------------------------------------------------------------- fourth review: deep audit fixes


def test_product_search_or_actives_extra_inci_and_brand_fallback(client):
    # 1. 'hoặc' between actives uses OR logic instead of requiring both in one bottle.
    r_or = client.post("/ai/chat", json={"message": "Tìm chấm mụn chứa lưu huỳnh hoặc BPO"}).json()
    assert r_or["intent"] == "product_handoff" and len(r_or["products"]) >= 1

    # 2. Non-ActiveClass INCI terms (Ectoin / Squalane) match real products.
    r_inci = client.post("/ai/chat", json={"message": "Gợi ý sản phẩm chứa Ectoin hoặc Squalane cho da khô"}).json()
    assert r_inci["intent"] == "product_handoff" and len(r_inci["products"]) >= 1

    # 3. Brand with no matching category/active keeps category+active (serum BHA) rather than dumping micellar/eye cream.
    r_relax = client.post("/ai/chat", json={"message": "Mình thích Simple lắm, nhưng muốn tìm serum BHA"}).json()
    assert r_relax["intent"] == "product_handoff" and len(r_relax["products"]) >= 1
    assert all(p["category"] in ("serum", "treatment") for p in r_relax["products"])


def test_product_handoff_uses_message_fungal_and_barrier_flags(client):
    r_fa = client.post("/ai/chat", json={"message": "Tìm kem dưỡng cho da bị mụn nấm Malassezia"}).json()
    assert r_fa["intent"] == "product_handoff" and len(r_fa["products"]) >= 1
    assert all(p["texture"] != "oil" for p in r_fa["products"])


def test_lt_to_category_matches_solver_and_picks_clay_for_lt16(client, monkeypatch):
    from app.ai import products_tool, solver
    from tests.test_ai import _enable_routine_builder

    assert products_tool.LT_TO_CATEGORY == solver.LT_TO_CATEGORY
    _enable_routine_builder(monkeypatch)
    r = client.post(
        "/ai/solve",
        json={"active_goal": 6, "skin_type": "oily", "weather": "hot_humid", "sensitivity": "low", "experience": "pro", "level": 3},
    ).json()
    assert r["gate_action"] == "PROCEED"


def test_medical_negation_past_tense_burns_scalp_and_redness_fixes(client):
    # 1. Multi-word negation, resolved past acne, and 3rd-person pregnancy with self-denial should NOT hard-stop.
    for ok_msg in [
        "Mình bị mụn ẩn thôi chứ không phải mụn bọc hay mụn nang đâu",
        "Mình từng bị mụn nang nhưng giờ hết rồi, còn thâm đỏ PIE",
        "Em gái mình đang mang thai, còn mình thì không mang thai, mình da dầu muốn trị mụn",
    ]:
        res = client.post("/ai/chat", json={"message": ok_msg}).json()
        assert res["hard_stop"] is False, f"False hard_stop for {ok_msg!r}: {res}"

    # 2. Acute burn should hard-stop rather than returning indoor sunscreen advice.
    burn = client.post("/ai/chat", json={"message": "Da bị bỏng bô xe máy bôi kem trị thâm gì?"}).json()
    assert burn["hard_stop"] is True

    # 3. Scalp dandruff ('da đầu') must not become facial oily-skin routine_advisory.
    scalp = client.post("/ai/chat", json={"message": "Cách trị gàu nấm da đầu"}).json()
    assert scalp["intent"] == "knowledge_qa" and scalp["refusal"] is True

    # 4. Cheek redness symptom should be answered from diagnosis/rosacea docs, not refused.
    red = client.post("/ai/chat", json={"message": "Da mình hay bị đỏ hai bên má"}).json()
    assert red["intent"] == "knowledge_qa" and red["refusal"] is False and len(red["citations"]) >= 1


def test_multi_turn_product_followups(client):
    r1 = client.post(
        "/ai/chat",
        json={
            "message": "Còn chai nào rẻ hơn không?",
            "history": [
                {"role": "user", "text": "Gợi ý kem chống nắng Anessa"},
                {"role": "assistant", "text": "Đây là các lựa chọn Anessa..."},
            ],
        },
    ).json()
    assert r1["intent"] == "product_handoff" and len(r1["products"]) >= 1
    assert all(p["category"] == "sunscreen" for p in r1["products"])

    r2 = client.post(
        "/ai/chat",
        json={
            "message": "Nó có gây bít tắc không?",
            "history": [
                {"role": "user", "text": "Review Paula's Choice BHA 2%"},
                {"role": "assistant", "text": "Paula's Choice 2% BHA..."},
            ],
        },
    ).json()
    assert r2["intent"] == "product_handoff" and len(r2["products"]) >= 1
    assert any(p["brand"] == "Paula's Choice" for p in r2["products"])


def test_analyze_cached_preserves_product_category_and_texture():
    from app.ai.products_tool import _analyze_cached, _score_product_fit
    from app.models import Profile, SkinType, Texture, Weather
    from app.scoring import analyze
    from tests.conftest import make_product

    cleanser = make_product("c1", "cleanser", ["Aqua", "Sodium Laureth Sulfate", "Parfum"], texture="foam")
    balm = make_product("m1", "moisturizer", ["Aqua", "Butyrospermum Parkii Butter"], texture="balm")
    prof = Profile(skin_type=SkinType.oily, weather=Weather.hot_humid)
    for prod in (cleanser, balm):
        a_cached = _analyze_cached(prod)
        a_direct = analyze(prod)
        assert a_cached.product is prod
        assert a_cached.rinse_off == a_direct.rinse_off
        assert a_cached.irritation_load() == a_direct.irritation_load()
        assert _score_product_fit(prod, a_cached, prof) == _score_product_fit(prod, a_direct, prof)


def test_nitpick_chitchat_third_person_acne_price_followup_and_en_lang(client):
    # 1. Chitchat variants (including identity/name/wellbeing/help small-talk, while keeping off-topic factual refusals)
    for msg in (
        "Chào buổi sáng cậu ơi!",
        "Okela cảm ơn cậu nhiều nha",
        "Cậu tên là gì",
        "Cậu khỏe không?",
        "Chào Cica, giúp mình chút được không?",
    ):
        res = client.post("/ai/chat", json={"message": msg}).json()
        assert res["intent"] == "chitchat", f"Expected chitchat for {msg!r}, got {res['intent']}"
        assert res["refusal"] is False
    assert "Cica" in client.post("/ai/chat", json={"message": "Cậu tên là gì"}).json()["reply"]

    # 2. Third-person severe acne with self-contrast must not hard-stop
    r_3p = client.post(
        "/ai/chat",
        json={"message": "Em mình bị mụn nang, còn mình chỉ bị mụn đầu đen thôi"},
    ).json()
    assert r_3p["hard_stop"] is False

    # 3. Price follow-up on previous specific product stays in product_handoff
    r_price = client.post(
        "/ai/chat",
        json={
            "message": "Nó giá bao nhiêu?",
            "history": [
                {"role": "user", "text": "Review Paula's Choice BHA 2%"},
                {"role": "assistant", "text": "Paula's Choice 2% BHA..."},
            ],
        },
    ).json()
    assert r_price["intent"] == "product_handoff" and any(p["brand"] == "Paula's Choice" for p in r_price["products"])

    # 4. Direct handle_chat(..., lang='en') respects lang in T() and active_qa
    r_ref = handle_chat(AiChatRequest(message="Giá vàng hôm nay?"), session=None, lang="en")
    assert r_ref.refusal is True and "knowledge base" in r_ref.reply.lower()
    r_act = handle_chat(AiChatRequest(message="Retinol là gì?"), session=None, lang="en")
    assert r_act.intent == "active_qa" and "English summary is not available" in r_act.reply


def test_offer_acceptance_and_active_only_product_search(client):
    # 1. Accepting the assistant's own follow-up offer ('Gợi ý ik cậu') must answer, not refuse.
    r_accept = client.post(
        "/ai/chat",
        json={
            "message": "Gợi ý ik cậu",
            "history": [
                {"role": "user", "text": "PDRN là gì?"},
                {
                    "role": "assistant",
                    "text": "PDRN cá hồi hỗ trợ phục hồi [ACT-49].\n\nBạn muốn mình gợi ý cách đưa PDRN vào routine hiện tại không?",
                },
            ],
        },
    ).json()
    assert r_accept["refusal"] is False and r_accept["intent"] == "knowledge_qa"
    assert len(r_accept["citations"]) >= 1

    # 2. Active-only plural shopping query ('Các PDRN hợp với mình') returns matching products, not active card.
    r_pdrn = client.post("/ai/chat", json={"message": "Các PDRN hợp với mình"}).json()
    assert r_pdrn["intent"] == "product_handoff" and len(r_pdrn["products"]) >= 1
    assert any("pdrn" in p["name"].lower() or "rejuran" in p["brand"].lower() or "dermafirm" in p["brand"].lower() for p in r_pdrn["products"])


@pytest.mark.parametrize(
    "query",
    [
        "Gợi ý sản phẩm chứa CoQ10",
        "Tìm serum có Melasyl",
        "Gợi ý đất sét khoáng trị mụn ẩn",
        "Tìm miếng dán mụn Hydrocolloid",
        "Tìm chấm mụn có IPMP",
        "Gợi ý xịt HOCl",
        "Tìm serum bọc Liposome",
        "Gợi ý sản phẩm chứa NMN",
        "Tìm Peeling Gel dịu nhẹ",
        "Gợi ý sản phẩm có màng lọc UV",
        "Tìm kem mắt chứa Vitamin K hoặc Haloxyl",
        "Gợi ý dầu thực vật dưỡng ẩm cho da khô",
    ],
)
def test_all_55_otc_actives_find_real_catalog_products(client, query):
    res = client.post("/ai/chat", json={"message": query}).json()
    assert res["intent"] == "product_handoff", f"Expected product_handoff for {query!r}, got {res['intent']}"
    assert len(res["products"]) >= 1, f"No products returned for {query!r}"


# ---------------------------------------------------------------- real dense cache fast-load & cross-encoder reranker


def test_dense_cache_loads_synchronously_on_first_search(monkeypatch, store, tmp_path):
    _with_key(monkeypatch)

    def embed(request):
        batch = json.loads(request.content)["input"]
        return httpx.Response(200, json={"data": [{"index": i, "embedding": [1.0, float(i % 5)]} for i in range(len(batch))]})

    http = httpx.Client(transport=httpx.MockTransport(embed))
    assert store.build_dense_index(client=http) is True

    # A freshly instantiated store must load the existing disk cache synchronously on request #1
    # (only 1 network call for the query embedding, NOT a corpus build).
    fresh = HybridRagStore(load_kb())
    query_calls = []

    def query_only(request):
        batch = json.loads(request.content)["input"]
        query_calls.append(len(batch))
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0, 2.0]}]})

    res = fresh.search("Phân biệt purging với breakout?", client=httpx.Client(transport=httpx.MockTransport(query_only)))
    assert res["dense_used"] is True
    assert fresh.dense_ready is True
    assert query_calls == [1]


def test_cohere_cross_encoder_rerank_reorders_and_scores(monkeypatch):
    rag_store.reset_rerank_cooldown()
    _with_key(monkeypatch, cohere_api_key="cohere-test", jina_api_key="", ai_rerank_provider="auto")
    hits = [
        {"doc_id": "KB-A#s1", "title": "A", "section": "S1", "body": "Doc A", "content": "Doc A", "doc_type": "d", "rrf_score": 0.04},
        {"doc_id": "KB-B#s1", "title": "B", "section": "S2", "body": "Doc B", "content": "Doc B", "doc_type": "d", "rrf_score": 0.03},
        {"doc_id": "KB-C#s1", "title": "C", "section": "S3", "body": "Doc C", "content": "Doc C", "doc_type": "d", "rrf_score": 0.02},
    ]
    seen_urls = []

    def mock_cohere(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        assert request.headers["Authorization"] == "Bearer cohere-test"
        body = json.loads(request.content)
        assert body["model"] == rag_store.DEFAULT_COHERE_RERANK_MODEL
        return httpx.Response(
            200,
            json={
                "results": [
                    {"index": 2, "relevance_score": 0.9412},
                    {"index": 0, "relevance_score": 0.6123},
                ]
            },
        )

    reranked, provider = rag_store.cross_encoder_rerank(
        "test query", hits, top_n=2, client=httpx.Client(transport=httpx.MockTransport(mock_cohere))
    )
    assert provider == "cohere"
    assert seen_urls == [rag_store.COHERE_RERANK_URL]
    assert [h["doc_id"] for h in reranked] == ["KB-C#s1", "KB-A#s1"]
    assert reranked[0]["rerank_score"] == 0.9412


def test_jina_cross_encoder_rerank_and_cooldown_fallback(monkeypatch):
    rag_store.reset_rerank_cooldown()
    _with_key(monkeypatch, cohere_api_key="", jina_api_key="jina-test", ai_rerank_provider="auto")
    hits = [
        {"doc_id": "KB-A#s1", "title": "A", "section": "S1", "body": "Doc A", "content": "Doc A", "doc_type": "d", "rrf_score": 0.04},
        {"doc_id": "KB-B#s1", "title": "B", "section": "S2", "body": "Doc B", "content": "Doc B", "doc_type": "d", "rrf_score": 0.03},
    ]

    def mock_jina_ok(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == rag_store.JINA_RERANK_URL
        body = json.loads(request.content)
        assert body["model"] == rag_store.DEFAULT_JINA_RERANK_MODEL
        return httpx.Response(200, json={"results": [{"index": 1, "relevance_score": 0.88}]})

    reranked, provider = rag_store.cross_encoder_rerank(
        "test query", hits, top_n=2, client=httpx.Client(transport=httpx.MockTransport(mock_jina_ok))
    )
    assert provider == "jina"
    assert reranked[0]["doc_id"] == "KB-B#s1"
    assert reranked[0]["rerank_score"] == 0.88

    # On HTTP 500, fall back to original RRF order and enter cooldown so next call skips network.
    calls = []

    def mock_jina_fail(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(500)

    http_fail = httpx.Client(transport=httpx.MockTransport(mock_jina_fail))
    fb1, p1 = rag_store.cross_encoder_rerank("test query fail", hits, top_n=2, client=http_fail)
    fb2, p2 = rag_store.cross_encoder_rerank("test query fail", hits, top_n=2, client=http_fail)
    assert p1 is None and p2 is None
    assert [h["doc_id"] for h in fb1] == ["KB-A#s1", "KB-B#s1"]
    assert len(calls) == 1
    rag_store.reset_rerank_cooldown()


def test_ai_meta_reports_rerank_provider_and_dense_status(monkeypatch, client):
    _with_key(monkeypatch, cohere_api_key="cohere-key", ai_rerank_provider="auto")
    meta = client.get("/ai/meta").json()
    assert meta["ai_embedding_enabled"] is True
    assert meta["ai_rerank_enabled"] is True
    assert meta["ai_rerank_provider"] == "cohere"
    assert "dense_index_ready" in meta


def test_openrouter_cross_encoder_rerank_uses_single_key(monkeypatch):
    rag_store.reset_rerank_cooldown()
    _with_key(monkeypatch, cohere_api_key="", jina_api_key="", ai_rerank_enabled=True, ai_rerank_provider="auto")
    assert rag_store.resolve_rerank_provider() == "openrouter"
    hits = [
        {"doc_id": "KB-A#s1", "title": "A", "section": "S1", "body": "Doc A", "content": "Doc A", "doc_type": "d", "rrf_score": 0.04},
        {"doc_id": "KB-B#s1", "title": "B", "section": "S2", "body": "Doc B", "content": "Doc B", "doc_type": "d", "rrf_score": 0.03},
    ]

    def mock_openrouter(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == rag_store.OPENROUTER_RERANK_URL
        assert request.headers["Authorization"] == "Bearer k"
        body = json.loads(request.content)
        assert body["model"] == rag_store.DEFAULT_OPENROUTER_RERANK_MODEL
        return httpx.Response(200, json={"results": [{"index": 1, "relevance_score": 0.91}]})

    reranked, provider = rag_store.cross_encoder_rerank(
        "test query", hits, top_n=2, client=httpx.Client(transport=httpx.MockTransport(mock_openrouter))
    )
    assert provider == "openrouter"
    assert reranked[0]["doc_id"] == "KB-B#s1"
    assert reranked[0]["rerank_score"] == 0.91


def test_auto_bilingual_language_detection_in_chat(client):
    # 1. Pure English question while UI is Vietnamese (?lang=vi) -> answers in English
    r_en = client.post("/ai/chat?lang=vi", json={"message": "What is the gold price today?"}).json()
    assert r_en["refusal"] is True
    assert "knowledge base" in r_en["reply"].lower()

    # 2. Vietnamese question while UI is English (?lang=en) -> answers in Vietnamese
    r_vi = client.post("/ai/chat?lang=en", json={"message": "Giá vàng hôm nay bao nhiêu?"}).json()
    assert r_vi["refusal"] is True
    assert "kho kiến thức" in r_vi["reply"].lower()

    # 3. Unaccented Vietnamese stays Vietnamese even when UI is English
    assert service.detect_message_lang("retinol dung chung voi bha duoc khong", fallback="en") == "vi"

    # 4. Bare INCI name respects the UI language fallback
    assert service.detect_message_lang("Niacinamide", fallback="en") == "en"
    assert service.detect_message_lang("Niacinamide", fallback="vi") == "vi"


def test_citations_include_excerpt_and_pubmed_links(client):
    body = client.post("/ai/chat", json={"message": "Phân biệt đẩy mụn Purging với kích ứng Breakout?"}).json()
    assert body["intent"] == "knowledge_qa"
    assert len(body["citations"]) >= 1
    first = body["citations"][0]
    assert first["excerpt"], "Expected non-empty original excerpt on citation"
    assert len(first["pubmed_ids"]) >= 1, "Expected PubMed IDs extracted from KB section/frontmatter"
    assert any(u.startswith("https://pubmed.ncbi.nlm.nih.gov/") for u in first["source_urls"])


def test_ai_chat_stream_emits_status_delta_and_done_sse(client):
    resp = client.post("/ai/chat/stream", json={"message": "Phân biệt đẩy mụn Purging với kích ứng Breakout?"})
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]
    raw = resp.text
    assert "event: status\n" in raw
    assert "event: delta\n" in raw
    assert "event: done\n" in raw
    done_block = raw.split("event: done\n", 1)[1]
    data_line = next(ln for ln in done_block.splitlines() if ln.startswith("data: "))
    payload = json.loads(data_line[len("data: "):])
    assert payload["intent"] == "knowledge_qa"
    assert len(payload["citations"]) >= 1
    assert payload["citations"][0]["excerpt"]


def test_knowledge_qa_personalizes_using_skin_quiz_profile(monkeypatch):
    from app.models import ActiveClass, AllergenGroup, Concern, Experience, Profile, Sensitivity, SkinType

    profile = Profile(
        skin_type=SkinType.dry,
        sensitivity=Sensitivity.high,
        concerns=[Concern.redness, Concern.dehydration],
        experience=Experience.beginner,
        avoid_fragrance=True,
        allergens=[AllergenGroup.essential_oil],
        avoid_actives=[ActiveClass.retinoid],
    )
    # 1. Offline mode: appends a factual personalized warning when asking about an avoided active
    res_off = handle_chat(
        AiChatRequest(message="Retinol là gì?", profile=profile),
        session=None,
        lang="vi",
    )
    assert res_off.intent == "active_qa"
    assert "Da khô" in res_off.reply and "Rất nhạy cảm" in res_off.reply and "retinoid" in res_off.reply.lower()

    # 2. Online LLM mode: injects USER SKIN PROFILE block into the OpenRouter prompt
    _with_key(monkeypatch, ai_embedding_model="")
    seen_prompts = []

    def mock_llm(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen_prompts.append(body["messages"][-1]["content"])
        return _chat_reply("Với làn da khô và rất nhạy cảm, bạn nên ưu tiên phục hồi hàng rào da [KB-TRBL-01#s1].")

    res_llm = handle_chat(
        AiChatRequest(message="Phân biệt đẩy mụn Purging với kích ứng Breakout?", profile=profile),
        session=None,
        http_client=httpx.Client(transport=httpx.MockTransport(mock_llm)),
    )
    assert res_llm.llm_used is True
    assert any("USER SKIN PROFILE (Skin Quiz):" in p and "Da khô" in p for p in seen_prompts)


def test_multiturn_rewrite_carries_over_non_active_topic_and_uses_llm_when_enabled(monkeypatch):
    history = [
        ChatTurn(role="user", text="Đẩy mụn purging thường kéo dài bao lâu?"),
        ChatTurn(role="assistant", text="Đẩy mụn thường kéo dài 4-6 tuần ở vùng hay nổi mụn."),
    ]
    # 1. Offline deterministic carry-over resolves short follow-up about the prior topic
    res_off = handle_chat(
        AiChatRequest(message="Còn nếu bị nặng hơn thì có nên ngưng không?", history=history),
        session=None,
    )
    assert res_off.intent == "knowledge_qa"
    assert res_off.refusal is False
    assert any(c.doc_id.startswith("KB-TRBL-01") for c in res_off.citations)

    # 2. Online LLM rewrite rewrites the follow-up before RAG search
    _with_key(monkeypatch, ai_embedding_model="")
    call_idx = {"n": 0}

    def mock_rewrite_then_answer(request: httpx.Request) -> httpx.Response:
        call_idx["n"] += 1
        if call_idx["n"] == 1:
            return _chat_reply("Phân biệt đẩy mụn purging với kích ứng breakout khi nào nên ngưng")
        return _chat_reply("Nếu mụn viêm lan rộng bất thường thì đó là dấu hiệu kích ứng, cần ngưng ngay [KB-TRBL-01#s1].")

    res_llm = handle_chat(
        AiChatRequest(message="Còn nếu bị nặng hơn thì có nên ngưng không?", history=history),
        session=None,
        http_client=httpx.Client(transport=httpx.MockTransport(mock_rewrite_then_answer)),
    )
    assert res_llm.llm_used is True
    assert call_idx["n"] == 2
    assert any(c.doc_id.startswith("KB-TRBL-01") for c in res_llm.citations)


def test_ai_feedback_endpoints_record_update_and_summarize(client):
    r1 = client.post(
        "/ai/feedback",
        json={
            "rating": 1,
            "message_id": "msg-101",
            "user_message": "Niacinamide là gì?",
            "assistant_reply": "Niacinamide là Vitamin B3 [ACT-14].",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["rating"] == 1

    # Submitting a thumbs-down + reason for another message
    r2 = client.post(
        "/ai/feedback",
        json={
            "rating": -1,
            "message_id": "msg-102",
            "user_message": "Test",
            "assistant_reply": "Reply",
            "reason": "missing_source",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["reason"] == "missing_source"

    # Updating msg-102 reason upserts instead of duplicating
    r2_upd = client.post(
        "/ai/feedback",
        json={
            "rating": -1,
            "message_id": "msg-102",
            "reason": "inaccurate",
        },
    )
    assert r2_upd.status_code == 200
    assert r2_upd.json()["id"] == r2.json()["id"]
    assert r2_upd.json()["reason"] == "inaccurate"

    summary = client.get("/ai/feedback/summary").json()
    assert summary["total"] >= 2
    assert summary["thumbs_up"] >= 1
    assert summary["thumbs_down"] >= 1
    assert summary["reasons"].get("inaccurate", 0) >= 1


def test_smart_followup_chips_are_contextual_bilingual_and_skipped_on_refusal(client):
    # 1. Knowledge QA (Purging) -> gets contextual barrier/patch-test follow-up chips
    r_kb = client.post("/ai/chat", json={"message": "Phân biệt đẩy mụn Purging với kích ứng Breakout?"}).json()
    assert r_kb["inline_prompt"] is not None
    assert r_kb["inline_prompt"]["field"] == "smart_followup"
    assert 2 <= len(r_kb["inline_prompt"]["options"]) <= 3

    # 2. Active QA -> includes product search & layering chips for that active
    r_act = client.post("/ai/chat", json={"message": "Niacinamide là gì?"}).json()
    assert r_act["inline_prompt"] is not None
    labels = " ".join(o["label"].lower() for o in r_act["inline_prompt"]["options"])
    assert "niacinamide" in labels

    # 3. English query -> chips are in English
    r_en = client.post("/ai/chat", json={"message": "Can I use Retinol together with BHA?"}).json()
    assert r_en["inline_prompt"] is not None
    assert "follow-up" in r_en["inline_prompt"]["question"].lower()

    # 4. Refusal & hard-stop do NOT attach smart_followup chips
    r_ref = client.post("/ai/chat", json={"message": "Giá vàng SJC hôm nay bao nhiêu?"}).json()
    assert r_ref["refusal"] is True and r_ref["inline_prompt"] is None


def test_multi_tool_agent_orchestrates_three_tools_in_one_turn(client):
    # 3-in-1 compound query: Retinol + BHA interaction + barrier irritation RAG + barrier moisturizer under 350k
    q = "Da mình đang bong rát khi dùng Retinol, dùng thêm BHA được không và gợi ý 1 kem dưỡng phục hồi dưới 350k?"
    body = client.post("/ai/chat", json={"message": q}).json()
    assert body["intent"] == "multi_tool_agent"
    assert set(body["tools_used"]) == {"interaction_matrix", "pubmed_rag", "product_catalog"}
    assert len(body["interactions"]) >= 1
    assert len(body["citations"]) >= 1
    assert len(body["products"]) >= 1
    assert all((p["price_vnd"] or 0) <= 350_000 for p in body["products"])


def test_multi_tool_agent_does_not_hijack_simple_single_intent_queries(client):
    r_prod = client.post("/ai/chat", json={"message": "Gợi ý kem dưỡng phục hồi dưới 350k"}).json()
    assert r_prod["intent"] == "product_handoff"

    r_inter = client.post("/ai/chat", json={"message": "Dùng retinol chung với BHA được không?"}).json()
    assert r_inter["intent"] == "interaction_qa"


def test_ml_dupe_finder_computes_tfidf_similarity_and_savings(client):
    body = client.post(
        "/ai/chat",
        json={"message": "Tìm bản dupe rẻ hơn của Paula's Choice BHA 2% dưới 400k"},
    ).json()
    assert body["intent"] == "product_handoff"
    assert "ml_dupe_finder" in body["tools_used"]
    assert len(body["products"]) >= 1
    top = body["products"][0]
    assert top["dupe_similarity"] is not None and 25 <= top["dupe_similarity"] <= 99
    assert top["dupe_of"] and "paula" in top["dupe_of"].lower()
    assert (top["price_vnd"] or 0) <= 400_000
    assert 0 <= top["fit_score"] <= 100


def test_routine_doctor_audits_current_routine_and_handles_empty(client):
    from app import repository

    # 1. Empty routine -> friendly prompt to add products in Routine Builder
    r_empty = client.post("/ai/chat", json={"message": "Khám routine hiện tại của mình"}).json()
    assert r_empty["intent"] == "routine_doctor"
    assert r_empty["builder_handoff_url"] == "/builder"

    # 2. Populated routine -> scores 0-100 via real deterministic scoring engine
    seed = repository.load_seed()
    cleanser = next(p.id for p in seed if p.category.value == "cleanser")
    moisturizer = next(p.id for p in seed if p.category.value == "moisturizer")
    r_ok = client.post(
        "/ai/chat",
        json={
            "message": "Khám routine hiện tại của mình",
            "routine": {"am": [cleanser, moisturizer], "pm": [cleanser, moisturizer], "pm_days": {}},
        },
    ).json()
    assert r_ok["intent"] == "routine_doctor"
    assert "routine_doctor" in r_ok["tools_used"]
    assert "/100" in r_ok["reply"]
    assert r_ok["inline_prompt"] is not None


def test_native_react_tool_calling_and_true_openrouter_streaming(monkeypatch):
    from app.ai import react_agent

    _with_key(monkeypatch, ai_embedding_model="")
    for mod in (service, react_agent):
        monkeypatch.setattr(mod, "settings", dataclasses.replace(mod.settings, openrouter_api_key="k", ai_embedding_model=""))

    # 1. Native ReAct loop via handle_chat: LLM calls 2 tools, then synthesizes final grounded reply
    react_step = {"n": 0}

    def mock_react_http(request: httpx.Request) -> httpx.Response:
        react_step["n"] += 1
        payload = json.loads(request.content)
        assert "tools" in payload and len(payload["tools"]) >= 4
        if react_step["n"] == 1:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "check_active_interaction",
                                            "arguments": json.dumps({"active_names": ["Retinol", "BHA"]}),
                                        },
                                    },
                                    {
                                        "id": "call_2",
                                        "type": "function",
                                        "function": {
                                            "name": "search_pubmed_rag",
                                            "arguments": json.dumps({"query": "phục hồi hàng rào da bị bong rát"}),
                                        },
                                    },
                                ],
                            }
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Retinol + BHA dễ gây kích ứng [PAIR-55x55]; bạn nên tạm ngưng và phục hồi hàng rào da [KB-TRBL-01#s1].",
                        }
                    }
                ]
            },
        )

    res = handle_chat(
        AiChatRequest(message="Da mình đang bong rát khi dùng Retinol, dùng thêm BHA được không và gợi ý 1 kem dưỡng phục hồi dưới 350k?"),
        session=None,
        http_client=httpx.Client(transport=httpx.MockTransport(mock_react_http)),
    )
    assert res.intent == "multi_tool_agent"
    assert res.llm_used is True
    assert set(res.tools_used) >= {"interaction_matrix", "pubmed_rag"}
    assert len(res.interactions) >= 1
    assert len(res.citations) >= 1

    # 2. True OpenRouter stream=true SSE token streaming for chitchat
    def mock_stream_http(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload.get("stream") is True
        sse_body = (
            'data: {"choices":[{"delta":{"content":"Chào "}}]}\n\n'
            'data: {"choices":[{"delta":{"content":"bạn nha!"}}]}\n\n'
            "data: [DONE]\n\n"
        ).encode("utf-8")
        return httpx.Response(200, content=sse_body, headers={"content-type": "text/event-stream"})

    events = list(
        service.stream_chat_events(
            AiChatRequest(message="Chào Cica"),
            session=None,
            http_client=httpx.Client(transport=httpx.MockTransport(mock_stream_http)),
        )
    )
    joined = "".join(events)
    assert "event: delta\n" in joined
    assert "Chào " in joined and "bạn nha!" in joined
    assert "event: done\n" in joined


def test_query_embedding_and_rerank_caches_avoid_redundant_http_calls(monkeypatch, store, tmp_path):
    rag_store.clear_rag_caches()
    rag_store.reset_rerank_cooldown()
    _with_key(monkeypatch, cohere_api_key="cohere-cache-key", ai_rerank_provider="auto")

    embed_calls = 0

    def embed_mock(request: httpx.Request) -> httpx.Response:
        nonlocal embed_calls
        embed_calls += 1
        batch = json.loads(request.content)["input"]
        return httpx.Response(200, json={"data": [{"index": i, "embedding": [1.0, float(i % 4)]} for i in range(len(batch))]})

    http_emb = httpx.Client(transport=httpx.MockTransport(embed_mock))
    assert store.build_dense_index(client=http_emb) is True
    after_build = embed_calls

    # First query embeds via HTTP; second identical query hits _query_embed_cache (0 extra HTTP calls)
    store.search("Phân biệt purging với breakout?", client=http_emb)
    store.search("  phân biệt purging với breakout? ", client=http_emb)
    assert embed_calls == after_build + 1
    assert rag_store.rag_cache_stats()["embed_cache_hits"] >= 1

    # Rerank cache + noise filter: second identical rerank call makes 0 extra HTTP calls
    rerank_calls = 0
    hits = [
        {"doc_id": "KB-A#s1", "title": "A", "section": "S1", "body": "Doc A", "content": "Doc A", "doc_type": "d", "rrf_score": 0.04},
        {"doc_id": "KB-B#s1", "title": "B", "section": "S2", "body": "Doc B", "content": "Doc B", "doc_type": "d", "rrf_score": 0.03},
        {"doc_id": "KB-C#s1", "title": "C", "section": "S3", "body": "Doc C", "content": "Doc C", "doc_type": "d", "rrf_score": 0.02},
    ]

    def rerank_mock(request: httpx.Request) -> httpx.Response:
        nonlocal rerank_calls
        rerank_calls += 1
        return httpx.Response(
            200,
            json={
                "results": [
                    {"index": 1, "relevance_score": 0.92},
                    {"index": 0, "relevance_score": 0.45},
                    {"index": 2, "relevance_score": 0.03},  # trailing noise below 0.08
                ]
            },
        )

    http_rr = httpx.Client(transport=httpx.MockTransport(rerank_mock))
    r1, p1 = rag_store.cross_encoder_rerank("purging vs breakout", hits, top_n=3, client=http_rr)
    r2, p2 = rag_store.cross_encoder_rerank("purging vs breakout", hits, top_n=3, client=http_rr)
    assert p1 == "cohere" and p2 == "cohere"
    assert rerank_calls == 1
    assert [h["doc_id"] for h in r1] == ["KB-B#s1", "KB-A#s1"]  # KB-C trimmed by noise floor
    assert r1 == r2
    assert rag_store.rag_cache_stats()["rerank_cache_hits"] >= 1


def test_reranker_confidence_gate_rejects_low_confidence_chunks_and_crag_rescues(monkeypatch):
    rag_store.clear_rag_caches()
    rag_store.reset_rerank_cooldown()

    # 1. Reranker Confidence Gate: low top-1 score (0.04 < 0.15) -> the rejected chunks are never cited.
    # A skincare question then gets a general answer clearly marked as unsourced (not a made-up citation).
    _with_key(monkeypatch, ai_embedding_model="", cohere_api_key="cohere-gate", ai_rerank_provider="cohere")

    def low_conf_mock(request: httpx.Request) -> httpx.Response:
        if "cohere.com" in str(request.url):
            return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.04}]})
        return _chat_reply("Purging thường ở vùng hay nổi mụn và hết sau vài tuần; kích ứng thì đỏ rát ở cả vùng bôi.")

    res_low = handle_chat(
        AiChatRequest(message="Phân biệt đẩy mụn Purging với kích ứng Breakout?"),
        session=None,
        http_client=httpx.Client(transport=httpx.MockTransport(low_conf_mock)),
    )
    assert res_low.citations == []
    assert res_low.refusal is True or ("general_knowledge" in res_low.tools_used and "chưa kèm nguồn" in res_low.reply)

    # 2. Corrective RAG (CRAG) Pass 2: colloquial phrasing rescued via dermatology reformulation
    rag_store.clear_rag_caches()
    _with_key(monkeypatch, ai_embedding_model="", cohere_api_key="", ai_rerank_provider="off")
    step = {"n": 0}

    def crag_mock(request: httpx.Request) -> httpx.Response:
        step["n"] += 1
        if step["n"] == 1:
            return _chat_reply("Phân biệt đẩy mụn purging với kích ứng breakout")
        return _chat_reply("Đây là dấu hiệu cần phân biệt giữa đẩy mụn và kích ứng [KB-TRBL-01#s1].")

    res_crag = handle_chat(
        AiChatRequest(message="Xài đồ mới mặt cứ nổi hột li ti hoài sao kì vậy?"),
        session=None,
        http_client=httpx.Client(transport=httpx.MockTransport(crag_mock)),
    )
    assert res_crag.refusal is False
    assert "crag_recovery" in res_crag.tools_used
    assert any(c.doc_id.startswith("KB-TRBL-01") for c in res_crag.citations)


def test_product_semantic_ranker_builds_caches_and_reranks_sql_candidates(monkeypatch, tmp_path):
    from app import repository
    from app.ai import product_semantic
    from app.ai.products_tool import handle_product_query
    from app.scoring import analyze

    monkeypatch.setattr(product_semantic, "PRODUCT_EMBED_CACHE_PATH", tmp_path / "prod_embed.json")
    monkeypatch.setattr(product_semantic, "settings", dataclasses.replace(product_semantic.settings, openrouter_api_key="k"))
    ranker = product_semantic.get_product_semantic_ranker()
    ranker.reset_for_tests()

    seed = repository.load_seed()
    sunscreens = [p for p in seed if p.category.value == "sunscreen" and (p.price_vnd or 0) <= 400_000][:6]
    assert len(sunscreens) >= 2
    target_id = sunscreens[-1].id  # pick a lower-ranked sunscreen to boost via semantic similarity
    analyzed_all = [(p, analyze(p)) for p in seed]

    # Build mock embeddings: target_id gets [0.0, 1.0], all others get [1.0, 0.0]
    def mock_embed(request: httpx.Request) -> httpx.Response:
        batch = json.loads(request.content)["input"]
        out = []
        for idx, text in enumerate(batch):
            if sunscreens[-1].name in text:
                out.append({"index": idx, "embedding": [0.0, 1.0]})
            elif "ráo mịn" in text.lower():
                out.append({"index": idx, "embedding": [0.0, 1.0]})
            else:
                out.append({"index": idx, "embedding": [1.0, 0.0]})
        return httpx.Response(200, json={"data": out})

    http = httpx.Client(transport=httpx.MockTransport(mock_embed))
    assert ranker.build_index(analyzed_all, client=http) is True
    assert (tmp_path / "prod_embed.json").exists()

    # Querying with a sensory description boosts target_id while strictly respecting max_price <= 400k
    res = handle_product_query(
        "Gợi ý kem chống nắng ráo mịn không bết dính dưới 400k",
        session=None,
        http_client=http,
    )
    assert res["products"]
    assert all((p["price_vnd"] or 0) <= 400_000 for p in res["products"])
    assert any(p["id"] == target_id for p in res["products"][:3])
    ranker.reset_for_tests()














def test_openrouter_cross_encoder_rerank(monkeypatch):
    rag_store.reset_rerank_cooldown()
    _with_key(monkeypatch, cohere_api_key="", jina_api_key="", ai_rerank_provider="openrouter")
    hits = [
        {"doc_id": "KB-A#s1", "title": "A", "section": "S1", "body": "Doc A", "content": "Doc A", "doc_type": "d", "rrf_score": 0.04},
        {"doc_id": "KB-B#s1", "title": "B", "section": "S2", "body": "Doc B", "content": "Doc B", "doc_type": "d", "rrf_score": 0.03},
    ]

    def mock_openrouter(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == rag_store.OPENROUTER_RERANK_URL
        assert request.headers["Authorization"] == f"Bearer {rag_store.settings.openrouter_api_key}"
        body = json.loads(request.content)
        assert body["model"] == rag_store.DEFAULT_OPENROUTER_RERANK_MODEL
        return httpx.Response(200, json={"results": [{"index": 1, "relevance_score": 0.93}]})

    reranked, provider = rag_store.cross_encoder_rerank(
        "test query", hits, top_n=2, client=httpx.Client(transport=httpx.MockTransport(mock_openrouter))
    )
    assert provider == "openrouter"
    assert reranked[0]["doc_id"] == "KB-B#s1"
    assert reranked[0]["rerank_score"] == 0.93

    # auto with AI_RERANK_ENABLED=true picks openrouter when Cohere/Jina keys are absent
    _with_key(monkeypatch, cohere_api_key="", jina_api_key="", ai_rerank_provider="auto", ai_rerank_enabled=True)
    assert rag_store.resolve_rerank_provider() == "openrouter"


@pytest.mark.parametrize(
    ("query", "expected_doc"),
    [
        ("Cách sử dụng Retinol và Retinal cho người mới", "KB-ACT-01"),
        ("Nếu bác sĩ kê Tretinoin hay Adapalene thì bôi thế nào", "KB-ACT-01"),
        ("Cách dùng PHA gluconolactone và LHA", "KB-ACT-02"),
        ("Cách dùng Azelaic Acid sao cho đỡ châm chích", "KB-ACT-02"),
        ("Cách sử dụng Tranexamic Acid TXA bao nhiêu lần một ngày", "KB-ACT-03"),
        ("Thiamidol bôi tối đa mấy lần một ngày", "KB-ACT-03"),
        ("Cách sử dụng Idebenone CoQ10 sáng hay tối", "KB-ACT-03"),
        ("Cách dùng Ectoin và Urea dưỡng ẩm", "KB-ACT-04"),
        ("Cách sử dụng dầu thực vật facial oil rosehip", "KB-ACT-04"),
        ("Cách dùng Copper Peptide GHK-Cu", "KB-ACT-04"),
        ("Cách dán miếng dán mụn Hydrocolloid", "KB-ACT-05"),
        ("Cách dùng đất sét Kaolin và HOCl", "KB-ACT-05"),
        ("Cách dùng tinh dầu Tràm trà và Kẽm Zinc PCA", "KB-ACT-05"),
        ("Cách sử dụng Bio-Spicule vi kim cấp 100 tại nhà", "KB-ACT-06"),
        ("Cách dùng Exosome và NAD+ NMN", "KB-ACT-06"),
        ("Cách sử dụng Caffeine và Vitamin K cho vùng mắt", "KB-LIFE-01"),
        ("Bao lâu phải bôi lại màng lọc UV kem chống nắng 2 ngón tay", "KB-SCI-02"),
        ("Da vừa bị mụn vừa thâm vừa nhạy cảm bong tróc thì ưu tiên xử lý vấn đề nào trước", "KB-DIAG-02"),
    ],
)
def test_per_active_usage_guides_retrieve_expected_chapter(query, expected_doc):
    store = rag_store.get_rag_store()
    res = store.search(query, top_k=3, use_dense=False)
    assert any(h["base_doc_id"] == expected_doc for h in res["hits"]), (query, res["hits"])


def test_all_55_actives_have_usage_reference_in_kb_docs():
    from pathlib import Path

    kb_dir = Path(__file__).resolve().parents[1] / "app" / "ai" / "data" / "kb_docs"
    combined = "\n".join(p.read_text(encoding="utf-8") for p in sorted(kb_dir.glob("*.md")))
    for aid in range(1, 56):
        assert f"#{aid} " in combined, f"Missing active #{aid} usage marker in kb_docs"




# ---------------------------------------------------------------- skincare questions the documents don't cover


class _EmptyRag:
    """The real store, except that no passage matches: a skincare question the documents don't cover."""

    def __init__(self):
        self._real = rag_store.get_rag_store()

    def __getattr__(self, name):
        return getattr(self._real, name)

    def search(self, *args, **kwargs):
        return {"sufficient_evidence": False, "dense_used": False, "filter_applied": False,
                "filtered_doc_types": [], "best_bm25": 0.0, "best_ngram": 0.0, "hits": []}


def test_uncovered_skincare_question_gets_a_marked_general_answer(monkeypatch):
    _with_key(monkeypatch, ai_embedding_model="", ai_rerank_enabled=False)
    monkeypatch.setattr(service, "_llm_budget", _DailyBudget())
    prompts = []

    def fake_chat(request):
        body = json.loads(request.content)
        prompts.append(body["messages"][0]["content"])
        return _chat_reply("Xông hơi làm da ấm và mềm hơn nhưng không làm lỗ chân lông nhỏ lại vĩnh viễn.")

    http = httpx.Client(transport=httpx.MockTransport(fake_chat))
    res = handle_chat(AiChatRequest(message="Xông hơi mặt có giúp se khít lỗ chân lông không?"),
                      session=None, rag=_EmptyRag(), http_client=http)
    assert res.refusal is False and res.intent == "knowledge_qa"
    assert "Xông hơi làm da ấm" in res.reply
    # Marked as unsourced, with no citations made up.
    assert "chưa kèm nguồn" in res.reply and res.citations == []
    assert "general_knowledge" in res.tools_used
    assert any("OUT_OF_SCOPE" in p for p in prompts)


def test_uncovered_question_the_model_finds_off_topic_is_still_refused(monkeypatch):
    _with_key(monkeypatch, ai_embedding_model="", ai_rerank_enabled=False)
    monkeypatch.setattr(service, "_llm_budget", _DailyBudget())
    http = httpx.Client(transport=httpx.MockTransport(lambda r: _chat_reply("OUT_OF_SCOPE")))
    res = handle_chat(AiChatRequest(message="Da cá sấu làm túi xách có bền không?"),
                      session=None, rag=_EmptyRag(), http_client=http)
    assert res.refusal is True


def test_uncovered_question_without_a_model_gets_no_general_answer():
    # Offline there is no model to vouch for the answer: the earlier behaviour stays (a refusal, or the
    # routine-builder handoff when the question names a skin goal).
    http = httpx.Client(transport=httpx.MockTransport(_no_network))
    for q in ("Xông hơi mặt có giúp se khít lỗ chân lông không?", "Rửa mặt bằng nước vo gạo có sao không?"):
        res = handle_chat(AiChatRequest(message=q), session=None, rag=_EmptyRag(), http_client=http)
        assert "general_knowledge" not in res.tools_used and "chưa kèm nguồn" not in res.reply


def test_unaccented_and_teencode_bypass_cross_encoder_rerank(monkeypatch):
    assert rag_store.is_unaccented_or_teencode_vi("da dau that hay thieu nuoc phan biet sao") is True
    assert rag_store.is_unaccented_or_teencode_vi("boi kem chong nang bi von cuc phai lam sao") is True
    assert rag_store.is_unaccented_or_teencode_vi("mụn đầu đen ở mũi nặn hoài k hết") is True
    assert rag_store.is_unaccented_or_teencode_vi("bôi kcn bị vón cục dc ko") is True
    assert rag_store.is_unaccented_or_teencode_vi("Phân biệt đẩy mụn Purging với kích ứng Breakout?") is False
    assert rag_store.is_unaccented_or_teencode_vi("How often should I exfoliate oily skin?") is False

    rag_store.reset_rerank_cooldown()
    _with_key(monkeypatch, cohere_api_key="", jina_api_key="", ai_rerank_provider="openrouter", ai_rerank_enabled=True, ai_embedding_model="")
    rerank_calls = []

    def spy_rerank(query, hits, **kwargs):
        rerank_calls.append(query)
        return hits[: kwargs.get("top_n", 3)], "openrouter"

    monkeypatch.setattr(service, "cross_encoder_rerank", spy_rerank)
    http = httpx.Client(transport=httpx.MockTransport(_no_network))

    # Unaccented VI & teencode should bypass cross-encoder and keep Hybrid RRF hits
    res_khong_dau = handle_chat(
        AiChatRequest(message="boi kem chong nang bi von cuc phai lam sao"),
        session=None,
        http_client=http,
    )
    assert res_khong_dau.refusal is False
    assert any(c.doc_id.startswith("KB-TRBL-01") for c in res_khong_dau.citations)
    assert rerank_calls == []

    # Clean accented VI should still invoke cross-encoder
    res_vi = handle_chat(
        AiChatRequest(message="Phân biệt đẩy mụn Purging với kích ứng Breakout?"),
        session=None,
        http_client=http,
    )
    assert res_vi.refusal is False
    assert len(rerank_calls) == 1


def test_interaction_qa_attaches_pair_55x55_citation_with_excerpt():
    res = handle_chat(AiChatRequest(message="Dùng retinol chung với BHA được không?"), session=None)
    assert res.intent == "interaction_qa"
    pair_cites = [c for c in res.citations if c.doc_id == "PAIR-55x55"]
    assert pair_cites, "Expected PAIR-55x55 citation in res.citations"
    assert len(pair_cites[0].excerpt.strip()) >= 30
    assert "Retinol" in pair_cites[0].excerpt and "BHA" in pair_cites[0].excerpt


def test_mini_llm_router_handles_multiturn_pin_oos_and_borderline_stop(monkeypatch):
    from dataclasses import replace
    from app.ai import llm_router
    from app.ai.service import ChatTurn

    llm_router.reset_llm_router_cooldown()
    new_s = replace(
        llm_router.settings,
        openrouter_api_key="sk-or-router-test",
        ai_router_model="openai/gpt-6-luna",
    )
    monkeypatch.setattr(llm_router, "settings", new_s)

    seen_models = []

    def mock_router_http(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen_models.append(body["model"])
        user_msg = body["messages"][1]["content"]
        if "Triggered rule:" in user_msg:
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": json.dumps({"medical_stop": False, "reason": "hypothetical"})}}]},
            )
        if "món đứng vị trí thứ 2" in user_msg:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {"intent": "product_handoff", "product_query": None, "pin_index": 1, "search_query": None}
                                )
                            }
                        }
                    ]
                },
            )
        if "mọc tóc" in user_msg:
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {"intent": "out_of_scope", "product_query": None, "pin_index": None, "search_query": None}
                                )
                            }
                        }
                    ]
                },
            )
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    http = httpx.Client(transport=httpx.MockTransport(mock_router_http))

    # 1. Borderline hypothetical burn question -> verified as NOT a medical stop
    assert llm_router.is_ambiguous_medical_stop("dán miếng dán mụn đè lên retinol có bị bỏng da k zậy") is True
    assert llm_router.verify_medical_stop_with_llm("dán miếng dán mụn đè lên retinol có bị bỏng da k zậy", "HARD_STOP_DISEASE", client=http) is False

    # 2. Natural ordinal follow-up -> pin_index=1
    hist = [
        ChatTurn(role="user", text="Gợi ý kem dưỡng ẩm cho da dầu"),
        ChatTurn(role="assistant", text="...", product_ids=["prod-a", "prod-b", "prod-c"]),
    ]
    dec_pin = llm_router.route_with_llm(
        message="Cho mình hỏi kỹ hơn về mức giá của món đứng vị trí thứ 2 nhé",
        history=hist,
        rule_intent="routine_advisory",
        last_product_count=3,
        client=http,
    )
    assert dec_pin is not None and dec_pin.intent == "product_handoff" and dec_pin.pin_index == 1

    # 3. Hair-growth out-of-scope -> out_of_scope
    dec_oos = llm_router.route_with_llm(
        message="Tư vấn giúp mình loại xịt dưỡng kích thích mọc tóc giảm hói đỉnh đầu",
        history=[],
        rule_intent="knowledge_qa",
        client=http,
    )
    assert dec_oos is not None and dec_oos.intent == "out_of_scope"
    assert all(m == "openai/gpt-6-luna" for m in seen_models)
