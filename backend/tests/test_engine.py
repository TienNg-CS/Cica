import itertools

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import main
from app.catalog import load_sample_catalog
from app.engine.conflicts import tokens
from app.engine.models import QuizAnswers
from app.engine.profile import build_profile
from app.engine.routine import build_routine
from app.engine.rules import load_rules

RULES = load_rules()
CATALOG = load_sample_catalog()
BY_ID = {p["id"]: p for p in CATALOG}


def run(**kw):
    base = dict(skin_type="combination", concerns=["acne"], sensitivity="low", budget="any",
                routine_size="standard", makeup="none", environment="mixed", style="no_preference")
    base.update(kw)
    answers = QuizAnswers(**base)
    return build_routine(build_profile(answers), CATALOG), build_profile(answers)


def products(routine, period):
    return [BY_ID[s["product"]["id"]] for s in routine[period]]


def check_invariants(r, profile):
    for period in ("am", "pm"):
        ps = products(r, period)
        cats = [p["category"] for p in ps]
        assert "cleanser" in cats or not any(p["category"] == "cleanser" for p in CATALOG)
        if period == "am":
            assert "sunscreen" in cats
            for p in ps:
                assert not (tokens(p) & set(RULES["pm_only_tokens"])), p["name"]
        else:
            for p in ps:
                assert not (tokens(p) & set(RULES["am_only_tokens"])), p["name"]
        # không xung đột giữa các sản phẩm không rửa trôi cùng buổi
        leave_on = [p for p in ps if p["category"] not in RULES["rinse_off_categories"]]
        for a, b in itertools.combinations(leave_on, 2):
            ta, tb = tokens(a), tokens(b)
            for x, y in RULES["conflicts"]:
                assert not ((x in ta and y in tb) or (y in ta and x in tb)), (a["name"], b["name"])
    for p in products(r, "am") + products(r, "pm") + products(r, "weekly"):
        for tag in profile.avoid_tags:
            assert not p[tag], (tag, p["name"])
        for t in profile.avoid_tokens:
            assert t not in tokens(p)
        if profile.sensitive_mode:
            assert p["strength"] not in ("moderate", "strong")
            assert not (p["has_fragrance"] or p["has_drying_alcohol"] or p["has_essential_oils"])
        if p["category"] == "sunscreen":
            assert p["spf"] >= RULES["min_spf"]


def test_oily_acne_gets_acne_actives():
    r, _ = run(skin_type="oily", concerns=["acne", "oiliness"], style="western", routine_size="full")
    toks = set().union(*(tokens(p) for p in products(r, "am") + products(r, "pm")))
    assert toks & {"bha", "niacinamide", "azelaic", "benzoyl_peroxide", "retinoid"}


def test_sensitive_skin_is_gentle():
    r, profile = run(skin_type="dry", concerns=["redness"], sensitivity="high", routine_size="full")
    assert profile.sensitive_mode
    check_invariants(r, profile)


def test_low_budget_prices():
    r, _ = run(budget="low")
    for s in r["am"] + r["pm"]:
        if s["note"] is None or "ngân sách" not in s["note"]:
            assert s["product"]["price_vnd"] <= 250000


def test_korean_standard_adds_toner_or_essence_and_double_cleanse():
    r, _ = run(style="korean", makeup="makeup", concerns=["dehydration"])
    cats = [s["step"] for s in r["pm"]]
    assert "oil_cleanser" in cats
    assert {"toner", "essence"} & set(cats)


def test_western_prefers_serum_over_toner():
    r, _ = run(style="western", concerns=["dark_spots"])
    cats = [s["step"] for s in r["am"] + r["pm"]]
    assert "serum" in cats
    assert "toner" not in cats


def test_minimal_has_only_core_steps():
    r, _ = run(routine_size="minimal")
    assert {s["step"] for s in r["am"]} == {"cleanser", "moisturizer", "sunscreen"}


def test_beginner_gets_at_most_one_strong_product():
    r, _ = run(skin_type="oily", concerns=["acne", "aging", "blackheads"], style="western", routine_size="full")
    strong = {p["id"] for p in products(r, "am") + products(r, "pm") + products(r, "weekly") if p["strength"] == "strong"}
    assert len(strong) <= 1


def test_avoid_other_ingredient_is_respected():
    r, profile = run(avoid=["other"], avoid_other=["niacinamide"], concerns=["acne", "dark_spots"])
    for p in products(r, "am") + products(r, "pm"):
        assert "niacinamide" not in tokens(p)


def test_unsure_skin_type_is_inferred():
    _, profile = run(skin_type="unsure", concerns=["oiliness"])
    assert profile.skin_type == "combination" and profile.skin_type_inferred


def test_warnings_always_present():
    r, _ = run()
    assert len(r["warnings"]) >= 2


def test_too_many_concerns_rejected():
    with pytest.raises(ValidationError):
        QuizAnswers(skin_type="oily", concerns=["acne", "aging", "redness", "dullness"])


def test_invariants_over_many_answer_combinations():
    count = 0
    for st, sens, style, size, budget, makeup, conc, exp, avoid in itertools.product(
        ["oily", "dry", "combination", "normal"],
        ["low", "medium", "high"],
        ["western", "korean", "no_preference"],
        ["minimal", "standard", "full"],
        ["low", "mid", "any"],
        ["none", "makeup"],
        [["acne", "dark_spots"], ["aging"], ["redness", "dehydration"], []],
        [[], ["retinoid", "acids"]],
        [[], ["fragrance", "alcohol"]],
    ):
        r, profile = run(skin_type=st, sensitivity=sens, style=style, routine_size=size, budget=budget,
                         makeup=makeup, concerns=conc, experience=exp, avoid=avoid)
        check_invariants(r, profile)
        count += 1
    assert count > 1000


def test_routine_endpoint(monkeypatch):
    monkeypatch.setattr(main, "get_catalog", lambda: (CATALOG, "sample"))
    client = TestClient(main.app)
    r = client.post("/api/routine", json={"skin_type": "oily", "concerns": ["acne"], "style": "korean"})
    assert r.status_code == 200
    body = r.json()
    assert body["am"] and body["pm"] and body["warnings"]
    bad = client.post("/api/routine", json={"skin_type": "alien"})
    assert bad.status_code == 422


def test_makeup_frequency_controls_oil_cleanser():
    r, p = run(style="western", makeup="makeup", makeup_frequency="daily")
    assert p.oil_cleanser == "nightly" and "oil_cleanser" in [s["step"] for s in r["pm"]]

    r, p = run(style="western", makeup="makeup", makeup_frequency="often")
    assert p.oil_cleanser == "nightly"

    r, p = run(style="western", makeup="makeup", makeup_frequency="sometimes")
    assert p.oil_cleanser == "on_makeup_days"
    assert "oil_cleanser" not in [s["step"] for s in r["pm"]]
    assert "oil_cleanser" in [s["step"] for s in r["weekly"]]

    # Hàn vẫn double cleansing mỗi tối
    r, p = run(style="korean", makeup="makeup", makeup_frequency="sometimes")
    assert p.oil_cleanser == "nightly"

    # không trả lời -> mặc định hằng ngày
    _, p = run(style="western", makeup="makeup")
    assert p.oil_cleanser == "nightly"

    _, p = run(style="western", makeup="none")
    assert p.oil_cleanser == "none"
