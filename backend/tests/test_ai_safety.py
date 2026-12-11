"""The assistant must respect allergies and recognise pregnancy however it is phrased."""

import pytest

from app.ai.knowledge import detect_medical_stop

from .test_ai import _enable_routine_builder


@pytest.fixture
def routine_builder(monkeypatch):
    # The AI routine builder is paused by default (AI_ROUTINE_BUILDER_ENABLED); these tests check it when on.
    _enable_routine_builder(monkeypatch)

RETINOIDS = {1, 2, 4, 5, 6}
PROFILE = {"skin_type": "oily", "sensitivity": "low", "experience": "advanced"}


def _active_ids(body):
    card = body["routine_card"]
    assert card is not None, body
    return {s["active_id"] for steps in card["sessions"].values() for s in steps}


@pytest.mark.parametrize("avoid", [{"avoid_actives": ["retinoid"]}, {"avoid_ingredients": ["Retinol"]}])
def test_chat_respects_profile_avoid_list(client, routine_builder, avoid):
    r = client.post("/ai/chat", json={"message": "Lên routine chống lão hóa cho mình", "level": 3, "profile": {**PROFILE, **avoid}})
    assert not _active_ids(r.json()) & RETINOIDS


@pytest.mark.parametrize("phrase", ["mình dị ứng retinol", "I am allergic to retinol"])
def test_chat_respects_allergy_typed_in_the_message(client, routine_builder, phrase):
    r = client.post("/ai/chat", json={"message": f"Da dầu, {phrase}, lên routine chống lão hóa", "level": 3, "profile": PROFILE})
    assert not _active_ids(r.json()) & RETINOIDS


def test_quick_solve_respects_avoid_list_and_keeps_it_on_the_frame(client, routine_builder):
    r = client.post("/ai/solve", json={"active_goal": 14, "sensitivity": "low", "experience": "pro", "level": 3, "avoid_actives": ["retinoid"]})
    body = r.json()
    assert not _active_ids(body) & RETINOIDS
    frame = client.get(f"/frames/{body['frame']['id']}").json()
    assert frame["profile"]["avoid_actives"] == ["retinoid"]


@pytest.mark.parametrize("text", [
    "mình đang mang thai", "mình đang mang bầu", "mình đang có thai", "mình bầu 5 tháng",
    "I'm expecting a baby", "I am breast feeding",
])
def test_pregnancy_phrases_stop(text):
    assert detect_medical_stop(text)[0] == "HARD_STOP_MEDICAL"


@pytest.mark.parametrize("text", [
    "mình không mang thai, da dầu", "mình chưa có bầu", "I am not pregnant",
    "dùng nồng độ ở mức 3% được không", "mình bị mụn, dùng BHA mức 3% được không",
])
def test_no_false_stop(text):
    assert detect_medical_stop(text)[0] is None


def test_severe_acne_level_3_still_stops():
    assert detect_medical_stop("mụn của mình đang ở mức 3")[0] == "HARD_STOP_SEVERE_ACNE"
