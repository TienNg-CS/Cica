"""The assistant must recognise pregnancy however it is phrased."""
# (Avoid lists and allergies are applied by product search and the Routine builder; see test_ai.py
# and test_scorer.py.)

import pytest

from app.ai.knowledge import detect_medical_stop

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
