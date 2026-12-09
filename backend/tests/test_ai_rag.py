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
    assert any(c["doc_id"].startswith("DOC-TRBL-02") for c in body["citations"])


def test_single_active_problem_uses_the_playbook(client):
    body = client.post("/ai/chat", json={"message": "Kem chống nắng bị trôi thành vụn khi đánh nền"}).json()
    assert body["intent"] == "knowledge_qa"
    # The pilling playbook must lead, not the 'sunscreen indoors' FAQ that shares the noun.
    assert body["citations"][0]["doc_id"].startswith("DOC-TRBL-07")
    assert not any(line.startswith("#") for line in body["reply"].splitlines())  # no raw headings
    assert body["reply"].count("Tại sao bôi skincare hay KCN") == 1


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
        lambda r: _chat_reply("Purging khác kích ứng [DOC-TRBL-01#s1] [DOC-MADE-UP-7].")
    ))
    res = handle_chat(AiChatRequest(message="Phân biệt purging với breakout?"), session=None, http_client=http)
    assert res.llm_used is True
    assert "[DOC-TRBL-01#s1]" in res.reply and "DOC-MADE-UP-7" not in res.reply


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
