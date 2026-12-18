import re

import pytest

from app.models import Profile, Routine
from app.scoring import UnknownProductsError, score


def codes(result) -> set[str]:
    return {i.code for i in result.issues}


def criterion(result, key):
    return next(c for c in result.criteria if c.key == key)


def product(result, pid):
    return next(p for p in result.products if p.product_id == pid)


# ---------------------------------------------------------------- basics


def test_empty_routine(oily_profile, catalog):
    result = score(oily_profile, Routine(), catalog)
    assert result.total == 0
    assert codes(result) == {"empty"}


def test_unknown_product_raises(oily_profile, catalog):
    with pytest.raises(UnknownProductsError) as exc:
        score(oily_profile, Routine(am=["does-not-exist"]), catalog)
    assert exc.value.ids == ["does-not-exist"]


def test_basic_routine_scores_well(oily_profile, catalog, basic_routine):
    result = score(oily_profile, basic_routine, catalog)
    assert criterion(result, "conflicts").score == 100
    assert criterion(result, "completeness").score == 100
    assert criterion(result, "structure").score == 100
    assert not any(i.severity in ("danger", "warning") for i in result.issues)
    assert result.total >= 70


def test_warnings_cap_the_grade(catalog):
    profile = Profile(skin_type="oily")
    routine = Routine(am=["cleanser", "sunscreen"], pm=["cleanser"])  # no PM moisturizer
    result = score(profile, routine, catalog)
    assert any(i.severity == "warning" for i in result.issues)
    assert result.total <= 84
    assert result.grade != "Rất phù hợp"


def test_score_still_moves_when_warnings_are_present(catalog):
    # Both profiles trigger a warning, but the totals must still differ.
    routine = Routine(am=["cleanser", "vitc", "moisturizer", "sunscreen"], pm=["cleanser", "retinol", "moisturizer"])
    medium = score(Profile(skin_type="normal", sensitivity="medium"), routine, catalog)
    high = score(Profile(skin_type="normal", sensitivity="high"), routine, catalog)
    assert "irritation_overload" in codes(medium) and "irritation_overload" in codes(high)
    assert high.total < medium.total <= 84


def test_over_budget_alone_does_not_cap(catalog, basic_routine):
    result = score(Profile(skin_type="oily", budget_vnd=900_000), basic_routine, catalog)
    assert codes(result) & {"over_budget"}
    assert result.total > 84


def test_weights_sum_to_one(oily_profile, catalog, basic_routine):
    result = score(oily_profile, basic_routine, catalog)
    assert sum(c.weight for c in result.criteria) == pytest.approx(1.0)


def test_scoring_is_deterministic(oily_profile, catalog, basic_routine):
    assert score(oily_profile, basic_routine, catalog) == score(oily_profile, basic_routine, catalog)


# ---------------------------------------------------------------- conflicts


def test_retinoid_and_aha_same_night_is_danger(oily_profile, catalog):
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "glycolic", "retinol", "moisturizer"])
    result = score(oily_profile, routine, catalog)
    assert "retinoid_aha" in codes(result)
    assert criterion(result, "conflicts").score <= 65
    assert result.total <= 69  # danger cap
    assert product(result, "retinol").criteria[1].score < 100


def test_one_warning_per_conflicting_pair(oily_profile, catalog):
    from .conftest import make_product

    # A peel with AHA, BHA and PHA breaks three rules with a retinoid; it used to give three warnings.
    items = dict(catalog)
    items["peel"] = make_product("peel", "treatment", ["Aqua", "Glycolic Acid", "Salicylic Acid", "Gluconolactone"],
                                 actives=[{"name": "aha", "percent": 10}])
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "peel", "retinol", "moisturizer"])
    result = score(oily_profile, routine, items)
    pair = [i for i in result.issues if set(i.product_ids) == {"peel", "retinol"} and i.code.startswith("retinoid_")]
    assert len(pair) == 1
    issue = pair[0]
    assert issue.code == "retinoid_aha" and issue.severity == "danger" and issue.fix and issue.fix.pm_days
    assert "AHA" in issue.message and "BHA" in issue.message and "PHA" in issue.message
    sentences = re.split(r"(?<=\.)\s+", issue.message)
    assert len(sentences) == len(set(sentences)), issue.message
    # Same total penalty as the three rules: 35 + 30 + 10.
    assert criterion(result, "conflicts").score == 100 - 75


def test_splitting_actives_across_sessions_resolves_conflict(oily_profile, catalog):
    together = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "vitc", "retinol", "moisturizer"])
    split = Routine(am=["cleanser", "vitc", "moisturizer", "sunscreen"], pm=["cleanser", "retinol", "moisturizer"])
    assert "retinoid_vitc" in codes(score(oily_profile, together, catalog))
    assert "retinoid_vitc" not in codes(score(oily_profile, split, catalog))
    assert score(oily_profile, split, catalog).total > score(oily_profile, together, catalog).total


def test_rinse_off_products_do_not_conflict(oily_profile, catalog):
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["bha-cleanser", "retinol", "moisturizer"])
    assert "retinoid_bha" not in codes(score(oily_profile, routine, catalog))


def test_benzoyl_peroxide_rules(oily_profile, catalog):
    routine = Routine(am=["cleanser", "bpo", "vitc", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    assert "bpo_vitc" in codes(score(oily_profile, routine, catalog))


def test_duplicate_strong_active(oily_profile, catalog):
    second_bha = catalog["bha"].model_copy(update={"id": "bha-2", "name": "bha-2"})
    catalog = {**catalog, "bha-2": second_bha}
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "bha", "bha-2", "moisturizer"])
    assert "duplicate_active" in codes(score(oily_profile, routine, catalog))


# ---------------------------------------------------------------- completeness & structure


def test_missing_sunscreen_with_retinoid_is_danger(oily_profile, catalog):
    routine = Routine(am=["cleanser", "moisturizer"], pm=["cleanser", "retinol", "moisturizer"])
    result = score(oily_profile, routine, catalog)
    sunscreen_issue = next(i for i in result.issues if i.code == "missing_sunscreen")
    assert sunscreen_issue.severity == "danger"
    assert criterion(result, "completeness").score <= 60


def test_missing_pm_cleanser_and_moisturizer(oily_profile, catalog):
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["retinol"])
    result = score(oily_profile, routine, catalog)
    assert {"missing_cleanser", "missing_moisturizer"} <= codes(result)


def test_double_cleanse_suggestion(oily_profile, catalog):
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    # Only for people who wear makeup now and then: everyday sunscreen comes off with a cleanser.
    assert "double_cleanse" not in codes(score(oily_profile, routine, catalog))
    sometimes = oily_profile.model_copy(update={"makeup": "sometimes"})
    assert "double_cleanse" in codes(score(sometimes, routine, catalog))


def test_sunscreen_must_be_last(oily_profile, catalog):
    routine = Routine(am=["cleanser", "sunscreen", "moisturizer"], pm=["cleanser", "moisturizer"])
    result = score(oily_profile, routine, catalog)
    assert "order" in codes(result)
    assert any("bước cuối" in r for r in criterion(result, "structure").reasons)


def test_retinoid_in_the_morning(oily_profile, catalog):
    routine = Routine(am=["cleanser", "retinol", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    assert "retinoid_am" in codes(score(oily_profile, routine, catalog))


def test_duplicate_category(oily_profile, catalog):
    routine = Routine(am=["cleanser", "moisturizer", "fragrant-cream", "sunscreen"], pm=["cleanser", "moisturizer"])
    result = score(oily_profile, routine, catalog)
    assert "duplicate_category" in codes(result)
    assert product(result, "fragrant-cream").criteria[1].score < 100


# ---------------------------------------------------------------- profile-driven (dynamic) behaviour


def test_sensitive_skin_penalizes_fragrance(catalog):
    routine = Routine(am=["cleanser", "fragrant-cream", "sunscreen"], pm=["cleanser", "fragrant-cream"])
    tolerant = Profile(skin_type="normal", sensitivity="low")
    sensitive = Profile(skin_type="normal", sensitivity="high")
    fit_tolerant = product(score(tolerant, routine, catalog), "fragrant-cream").criteria[0].score
    fit_sensitive = product(score(sensitive, routine, catalog), "fragrant-cream").criteria[0].score
    assert fit_sensitive < fit_tolerant - 20


def test_avoid_fragrance_preference(catalog, basic_routine):
    routine = Routine(am=["cleanser", "fragrant-cream", "sunscreen"], pm=["cleanser", "moisturizer"])
    base = Profile(skin_type="normal")
    avoid = base.model_copy(update={"avoid_fragrance": True})
    assert score(avoid, routine, catalog).total < score(base, routine, catalog).total


def test_comedogenic_balm_hurts_oily_more_than_dry(catalog):
    routine = Routine(am=["cleanser", "coconut-balm", "sunscreen"], pm=["cleanser", "coconut-balm"])
    oily = score(Profile(skin_type="oily"), routine, catalog)
    dry = score(Profile(skin_type="dry"), routine, catalog)
    assert criterion(oily, "skin_fit").score < criterion(dry, "skin_fit").score


def test_irritation_tolerance_depends_on_experience_and_sensitivity(catalog):
    routine = Routine(am=["cleanser", "vitc", "moisturizer", "sunscreen"], pm=["cleanser", "retinol", "moisturizer"])
    advanced = Profile(skin_type="normal", experience="advanced")
    beginner_sensitive = Profile(skin_type="normal", experience="beginner", sensitivity="high")
    assert criterion(score(advanced, routine, catalog), "irritation").score == 100
    result = score(beginner_sensitive, routine, catalog)
    assert criterion(result, "irritation").score < 100
    assert "irritation_overload" in codes(result)


def test_concern_coverage(catalog):
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    profile = Profile(skin_type="oily", concerns=["acne", "dehydration"])
    result = score(profile, routine, catalog)
    assert criterion(result, "concerns").score == 50  # dehydration covered by the moisturizer, acne not
    assert "concern_uncovered" in codes(result)

    with_bha = routine.model_copy(update={"pm": ["cleanser", "bha", "moisturizer"]})
    assert criterion(score(profile, with_bha, catalog), "concerns").score == 100


def test_rinse_off_gives_half_concern_credit(catalog):
    profile = Profile(skin_type="oily", concerns=["acne"])
    routine = Routine(am=["sunscreen"], pm=["bha-cleanser", "moisturizer"])
    assert criterion(score(profile, routine, catalog), "concerns").score == 50


def test_budget(catalog, basic_routine):
    cost = 200_000 + 300_000 + 350_000 + 150_000
    within = score(Profile(skin_type="oily", budget_vnd=cost), basic_routine, catalog)
    over = score(Profile(skin_type="oily", budget_vnd=cost // 2), basic_routine, catalog)
    assert within.total_cost_vnd == cost
    assert criterion(within, "budget").score == 100
    assert criterion(over, "budget").score == 0
    assert "over_budget" in codes(over)


def test_changing_one_product_changes_the_score(oily_profile, catalog, basic_routine):
    before = score(oily_profile, basic_routine, catalog)
    swapped = basic_routine.model_copy(update={"am": ["cleanser", "coconut-balm", "sunscreen"]})
    after = score(oily_profile, swapped, catalog)
    assert after.total < before.total


def test_product_scores_cover_every_product_once(oily_profile, catalog, basic_routine):
    result = score(oily_profile, basic_routine, catalog)
    ids = [p.product_id for p in result.products]
    assert sorted(ids) == sorted(set(basic_routine.am + basic_routine.pm))
    assert product(result, "cleanser").sessions == ["am", "pm"]


def test_trace_acid_does_not_conflict_with_retinoid(oily_profile, catalog):
    from .conftest import make_product

    # A moisturizer with a pinch of lactic acid as pH adjuster, after the preservative.
    items = dict(catalog)
    items["ph-cream"] = make_product("ph-cream", "moisturizer", ["Aqua", "Glycerin", "Squalane", "Dimethicone", "Phenoxyethanol", "Lactic Acid"])
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "retinol", "ph-cream"])
    assert "retinoid_aha" not in codes(score(oily_profile, routine, items))


def test_sulfur_spot_treatment_with_retinoid_warns(oily_profile, catalog):
    from .conftest import make_product

    items = dict(catalog)
    items["sulfur"] = make_product("sulfur", "treatment", ["Sulfur 10%", "Zinc Oxide", "Talc"])
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "retinol", "sulfur", "moisturizer"])
    result = score(oily_profile, routine, items)
    assert "sulfur_drying" in codes(result)


# ---- weather and makeup in the skin profile


def test_heavy_cream_fits_less_in_humid_heat_than_in_dry_cold():
    from app.scoring import analyze
    from app.scoring.scorer import fit_details

    from .conftest import make_product

    cream = analyze(make_product("c", "moisturizer", ["Aqua", "Butyrospermum Parkii Butter"], texture="balm"))
    humid = Profile(skin_type="normal", weather="hot_humid")
    dry = Profile(skin_type="normal", weather="cold_dry")
    assert fit_details(cream, humid)[0] < fit_details(cream, dry)[0]


def test_cold_dry_air_flags_drying_alcohol_even_for_oily_skin():
    from app.scoring import analyze
    from app.scoring.scorer import fit_details

    from .conftest import make_product

    toner = analyze(make_product("t", "toner", ["Alcohol Denat.", "Aqua"]))
    assert fit_details(toner, Profile(skin_type="oily", weather="cold_dry"))[0] < fit_details(toner, Profile(skin_type="oily", weather="hot_humid"))[0]


def test_daily_makeup_needs_a_makeup_remover(catalog, basic_routine):
    no_remover = Routine(am=basic_routine.am, pm=["cleanser", "moisturizer"])
    daily = Profile(skin_type="oily", makeup="daily")
    none = Profile(skin_type="oily", makeup="none")
    assert "missing_makeup_remover" in codes(score(daily, no_remover, catalog))
    assert "missing_makeup_remover" not in codes(score(none, no_remover, catalog))
    assert "missing_makeup_remover" not in codes(score(daily, basic_routine, catalog))  # has the remover
    assert score(daily, basic_routine, catalog).total > score(daily, no_remover, catalog).total


def test_profile_defaults_keep_old_saved_profiles_valid():
    p = Profile.model_validate({"skin_type": "dry"})
    assert p.weather.value == "hot_humid" and p.makeup.value == "none"


# ---- review of the scoring: one issue per misplaced step, skin-type tolerance, budget, peels


def test_a_misplaced_step_is_reported_once(oily_profile, catalog):
    routine = Routine(am=["moisturizer", "sunscreen", "cleanser"], pm=["cleanser", "moisturizer"])
    result = score(oily_profile, routine, catalog)
    order = [i for i in result.issues if i.code == "order"]
    assert len(order) == 1 and order[0].product_ids == ["cleanser"]
    assert "bước đầu tiên" in order[0].message


def test_normal_and_combination_skin_tolerate_products_for_other_skin_types():
    from app.scoring import analyze
    from app.scoring.scorer import fit_details

    from .conftest import make_product

    for_oily = analyze(make_product("o", "moisturizer", ["Aqua"], skin_types=["oily"]))
    for_dry = analyze(make_product("d", "moisturizer", ["Aqua"], skin_types=["dry"]))
    assert not any(d < 0 for d, _ in fit_details(for_oily, Profile(skin_type="normal"))[1])
    assert not any(d < 0 for d, _ in fit_details(for_oily, Profile(skin_type="combination"))[1])
    assert any(d < 0 for d, _ in fit_details(for_dry, Profile(skin_type="oily"))[1])


def test_far_over_budget_is_not_a_great_fit(catalog, basic_routine):
    slightly = Profile(skin_type="oily", budget_vnd=1_100_000)  # routine costs about 1.2M
    far = Profile(skin_type="oily", budget_vnd=400_000)
    assert score(slightly, basic_routine, catalog).total >= 85
    assert score(far, basic_routine, catalog).total <= 84


def test_strong_peels_are_limited_to_a_night_or_two(catalog):
    from .conftest import make_product

    items = dict(catalog)
    items["peel"] = make_product("peel", "treatment", ["Aqua", "Glycolic Acid"], actives=[{"name": "aha", "percent": 30}])
    am = ["cleanser", "moisturizer", "sunscreen"]
    nightly = Routine(am=am, pm=["cleanser", "peel", "moisturizer"])
    weekly = Routine(am=am, pm=["cleanser", "peel", "moisturizer"], pm_days={"peel": [5]})
    profile = Profile(skin_type="normal", experience="intermediate")
    issue = next(i for i in score(profile, nightly, items).issues if i.code == "peel_frequency")
    assert issue.severity == "danger" and issue.fix.pm_days == {"peel": [0, 3]}
    assert "peel_frequency" not in codes(score(profile, weekly, items))
    assert score(profile, weekly, items).total > score(profile, nightly, items).total
    # In the morning it should move to the evening.
    morning = Routine(am=["cleanser", "peel", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    fix = next(i for i in score(profile, morning, items).issues if i.code == "peel_frequency").fix
    assert fix.move_to_pm == ["peel"]


def test_a_morning_moisturizer_is_optional(catalog):
    routine = Routine(am=["cleanser", "sunscreen"], pm=["cleanser", "moisturizer"])
    for skin in ("oily", "dry", "combination", "normal"):
        for weather in ("hot_humid", "ac_office", "cold_dry"):
            result = score(Profile(skin_type=skin, weather=weather), routine, catalog)
            assert not any(i.code == "missing_moisturizer" and i.session == "am" for i in result.issues), (skin, weather)
            assert criterion(result, "completeness").score == 100


def test_peels_named_as_peels_count_and_belong_in_the_evening(catalog):
    from .conftest import make_product

    items = dict(catalog)
    # No stated strength, but named as a peel and full of acids.
    items["peel"] = make_product("peel", "treatment", ["Aqua", "Glycolic Acid", "Lactic Acid", "Salicylic Acid"], name="AHA BHA 35 Peel")
    items["gommage"] = make_product("gommage", "treatment", ["Aqua", "Cellulose", "Glycolic Acid"], name="Apricot Peeling Gel")
    profile = Profile(skin_type="normal", experience="intermediate")
    morning = score(profile, Routine(am=["cleanser", "peel", "sunscreen"], pm=["cleanser", "moisturizer"]), items)
    weekly = score(profile, Routine(am=["cleanser", "sunscreen"], pm=["cleanser", "peel", "moisturizer"], pm_days={"peel": [5]}), items)
    assert "peel_frequency" in codes(morning) and morning.total < 70
    # Used as intended: no frequency issue, and the peel alone on its night is not an "overload".
    assert not {"peel_frequency", "irritation_overload"} & codes(weekly) and weekly.total >= 85
    # A Korean peeling gel is not treated as a peel.
    gel = score(profile, Routine(am=["cleanser", "sunscreen"], pm=["cleanser", "gommage", "moisturizer"]), items)
    assert "peel_frequency" not in codes(gel)


def test_aha_in_the_morning_is_a_warning(catalog):
    from .conftest import make_product

    items = dict(catalog)
    items["aha"] = make_product("aha", "toner", ["Aqua", "Glycolic Acid", "Glycerin"])
    profile = Profile(skin_type="normal", experience="intermediate")
    result = score(profile, Routine(am=["cleanser", "aha", "sunscreen"], pm=["cleanser", "moisturizer"]), items)
    issue = next(i for i in result.issues if i.code == "aha_am")
    assert issue.severity == "warning" and issue.fix.move_to_pm == ["aha"] and result.total <= 84


def test_new_classes_in_scoring(catalog):
    from app.scoring import analyze
    from app.scoring.scorer import fit_details

    from .conftest import make_product

    items = dict(catalog)
    items["spf-cream"] = make_product("spf-cream", "moisturizer", ["Aqua", "Zinc Oxide", "Glycerin"], name="Day Cream SPF 30")
    items["gel"] = make_product("gel", "treatment", ["Aqua", "Cellulose"], name="Peeling Gel")
    profile = Profile(skin_type="normal", experience="intermediate")
    # A moisturizer with SPF covers the sunscreen step.
    assert "missing_sunscreen" not in codes(score(profile, Routine(am=["cleanser", "spf-cream"], pm=["cleanser", "moisturizer"]), items))
    # A peeling gel every night is too often; twice a week is fine.
    nightly = score(profile, Routine(am=["cleanser", "sunscreen"], pm=["cleanser", "gel", "moisturizer"]), items)
    weekly = score(profile, Routine(am=["cleanser", "sunscreen"], pm=["cleanser", "gel", "moisturizer"], pm_days={"gel": [0, 3]}), items)
    assert "peeling_gel_frequency" in codes(nightly) and "peeling_gel_frequency" not in codes(weekly)
    # Leave-on clay dries dry skin.
    clay = analyze(make_product("c", "moisturizer", ["Kaolin", "Aqua"]))
    assert fit_details(clay, Profile(skin_type="dry"))[0] < fit_details(clay, Profile(skin_type="oily"))[0]


def test_every_table_active_maps_to_a_class():
    from app.ai.products_tool import SOLVER_ID_TO_ACTIVE_CLASS
    from app.ai.active_kb import ACTIVE_ID_TO_CLASS

    for aid in (20, 24, 38, 41, 42, 43, 46, 48, 50, 52, 54, 55):
        assert aid in ACTIVE_ID_TO_CLASS and ACTIVE_ID_TO_CLASS[aid] == SOLVER_ID_TO_ACTIVE_CLASS[aid]


# ---------------------------------------------------------------- false alarms found on the real catalog


def _gentle_base():
    from tests.conftest import make_product
    return {p.id: p for p in (
        make_product("cl", "cleanser", ["Aqua", "Glycerin", "Cocamidopropyl Betaine"], texture="gel"),
        make_product("mo", "moisturizer", ["Aqua", "Glycerin", "Ceramide NP"], texture="lotion"),
    )}


def test_acids_and_retinyl_in_a_sunscreen_are_not_treatments():
    # Lactic acid as a pH adjuster (EltaMD UV Clear), glycolic/salicylic for texture (Photoderm AKN),
    # retinyl palmitate as an antioxidant: no "AHA/retinoid in the morning", no skin-cycling count.
    from tests.conftest import make_product
    spf = make_product("spf", "sunscreen", [
        "Water", "Zinc Oxide", "Octinoxate", "Cyclopentasiloxane", "Niacinamide", "Glycerin",
        "Glycolic Acid", "Salicylic Acid", "Lactic Acid", "Retinyl Palmitate", "Phenoxyethanol",
    ])
    catalog = {**_gentle_base(), "spf": spf}
    result = score(Profile(skin_type="oily", experience="beginner", sensitivity="high"),
                   Routine(am=["cl", "mo", "spf"], pm=["cl", "mo"]), catalog)
    bad = {i.code for i in result.issues if i.severity != "info"}
    assert not bad & {"aha_am", "retinoid_am", "too_many_active_nights", "irritation_overload"}, bad
    # A sunscreen that states a strength is still taken at its word.
    strong = make_product("spf2", "sunscreen", ["Water", "Zinc Oxide", "Salicylic Acid 2%"])
    from app.scoring import analyze
    assert "bha" in analyze(strong).active_classes


def test_retinyl_palmitate_far_down_a_cream_is_a_trace():
    from tests.conftest import make_product
    from app.scoring import analyze
    filler = [f"Filler {i}" for i in range(16)]
    trace = make_product("c1", "moisturizer", ["Aqua", *filler, "Retinyl Palmitate"])
    assert "retinoid" not in analyze(trace).active_classes
    assert "retinoid" in analyze(make_product("c2", "serum", ["Aqua", "Retinyl Palmitate", "Glycerin"])).active_classes
    # Retinol stays a retinoid wherever it is listed: it works at 0.1%.
    assert "retinoid" in analyze(make_product("c3", "serum", ["Aqua", *filler, "Retinol"])).active_classes


def test_only_copper_peptides_clash_with_acids():
    from tests.conftest import make_product
    bha = make_product("bha", "serum", ["Aqua", "Salicylic Acid", "Glycerin"])
    signal = make_product("sig", "moisturizer", ["Aqua", "Glycerin", "Palmitoyl Tripeptide-1", "Acetyl Hexapeptide-8"])
    copper = make_product("cu", "serum", ["Aqua", "Glycerin", "Copper Tripeptide-1"])
    base = _gentle_base()
    for other, clash in ((signal, False), (copper, True)):
        catalog = {**base, "bha": bha, other.id: other}
        result = score(Profile(skin_type="normal"), Routine(pm=["cl", "bha", other.id, "mo"]), catalog)
        assert ("conflict_bha_peptide" in codes(result)) is clash, other.id


def test_overload_advice_on_a_rarely_used_product_is_to_pick_a_gentler_one():
    from tests.conftest import make_product
    strong = make_product("ret", "treatment", ["Aqua", "Retinol 1%"], actives=[{"name": "retinoid", "percent": 1}])
    catalog = {**_gentle_base(), "ret": strong}
    profile = Profile(skin_type="normal", experience="beginner", sensitivity="high")
    rare = score(profile, Routine(pm=["cl", "ret", "mo"], pm_days={"ret": [0, 3]}), catalog)
    issue = next(i for i in rare.issues if i.code == "irritation_overload")
    assert "dịu hơn" in issue.message and "thưa hơn" not in issue.message


def test_sunscreen_only_in_the_evening_is_danger_with_a_move_fix(oily_profile, catalog):
    result = score(oily_profile, Routine(am=["cleanser", "moisturizer"], pm=["cleanser", "moisturizer", "sunscreen"]), catalog)
    missing = next(i for i in result.issues if i.code == "missing_sunscreen")
    assert missing.severity == "danger"
    assert missing.fix is not None and missing.fix.move_to_am == ["sunscreen"]
    wrong = next(i for i in result.issues if i.code == "sunscreen_pm")
    assert wrong.severity == "warning" and wrong.product_ids == ["sunscreen"]
    assert result.total < 70


def test_sunscreen_in_both_sessions_is_no_longer_a_great_fit(oily_profile, catalog, basic_routine):
    good = score(oily_profile, basic_routine, catalog)
    both = score(oily_profile, Routine(am=basic_routine.am, pm=basic_routine.pm + ["sunscreen"]), catalog)
    assert "sunscreen_pm" in codes(both)
    assert "missing_sunscreen" not in codes(both)
    assert both.total < good.total and both.total <= 84
    fix = next(i.fix for i in both.issues if i.code == "sunscreen_pm")
    assert fix.move_to_am == ["sunscreen"] and "buổi tối" in fix.label.lower()


def test_evening_sunscreen_is_not_reported_as_out_of_order(oily_profile, catalog, basic_routine):
    result = score(oily_profile, Routine(am=basic_routine.am, pm=["cleanser", "sunscreen", "moisturizer"]), catalog)
    assert "order" not in codes(result)
    assert "sunscreen_pm" in codes(result)


def test_makeup_remover_in_the_morning_is_noted(oily_profile, catalog, basic_routine):
    result = score(oily_profile, Routine(am=["remover"] + basic_routine.am, pm=basic_routine.pm), catalog)
    issue = next(i for i in result.issues if i.code == "makeup_remover_am")
    assert issue.severity == "info" and issue.fix.move_to_pm == ["remover"]


def test_empty_morning_is_flagged(oily_profile, catalog):
    result = score(oily_profile, Routine(am=[], pm=["cleanser", "moisturizer"]), catalog)
    assert {"empty_am", "missing_sunscreen"} <= codes(result)
