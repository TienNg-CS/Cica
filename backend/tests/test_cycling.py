"""Weekly evening schedule (skin cycling), conflicts per night and fix suggestions."""

import pytest
from pydantic import ValidationError

from app.models import ALL_DAYS, Profile, Routine
from app.scoring import score
from app.scoring.schedule import split_days


def codes(result) -> set[str]:
    return {i.code for i in result.issues}


def issue(result, code):
    return next(i for i in result.issues if i.code == code)


def criterion(result, key):
    return next(c for c in result.criteria if c.key == key)


BASE_PM = ["cleanser", "glycolic", "retinol", "moisturizer"]
AM = ["cleanser", "moisturizer", "sunscreen"]


@pytest.fixture
def advanced():
    return Profile(skin_type="normal", experience="advanced")


# ---------------------------------------------------------------- model


def test_routine_days_validation_and_cleanup():
    r = Routine(pm=["a", "b"], pm_days={"a": [4, 0, 0], "b": list(ALL_DAYS), "gone": [1]})
    assert r.pm_days == {"a": [0, 4]}  # sorted, unique; "every day" and unknown products dropped
    assert r.night(0) == ["a", "b"] and r.night(1) == ["b"]
    with pytest.raises(ValidationError):
        Routine(pm=["a"], pm_days={"a": [7]})


def test_split_days():
    assert split_days(list(ALL_DAYS), list(ALL_DAYS)) == ([0, 2, 4], [1, 3, 5])
    assert split_days([0, 2, 4], list(ALL_DAYS)) == ([0, 2, 4], [1, 3, 5, 6])
    assert split_days([0, 2], [0, 2]) == ([0], [2])
    assert split_days([3], [3]) == ([3], [4])


# ---------------------------------------------------------------- conflicts per night


def test_conflict_every_night_suggests_a_split(advanced, catalog):
    result = score(advanced, Routine(am=AM, pm=BASE_PM), catalog)
    conflict = issue(result, "retinoid_aha")
    assert conflict.severity == "danger" and conflict.days == []  # every night
    assert conflict.fix is not None
    days = conflict.fix.pm_days
    assert set(days) == {"glycolic", "retinol"}
    assert not set(days["glycolic"]) & set(days["retinol"])


def test_applying_the_fix_removes_the_conflict(advanced, catalog):
    before = score(advanced, Routine(am=AM, pm=BASE_PM), catalog)
    fix = issue(before, "retinoid_aha").fix
    after = score(advanced, Routine(am=AM, pm=BASE_PM, pm_days=fix.pm_days), catalog)
    assert "retinoid_aha" not in codes(after)
    assert criterion(after, "conflicts").score == 100
    assert after.total > before.total


def test_conflict_only_on_shared_nights(advanced, catalog):
    routine = Routine(am=AM, pm=BASE_PM, pm_days={"glycolic": [0, 4], "retinol": [0, 1, 5]})
    conflict = issue(score(advanced, routine, catalog), "retinoid_aha")
    assert conflict.days == [0]
    assert "tối t2" in conflict.message.lower()


def test_conflict_counted_once_for_several_nights(advanced, catalog):
    # Same conflict on Mon and Wed, but nights differ by an extra serum -> two night groups.
    routine = Routine(am=AM, pm=["cleanser", "glycolic", "retinol", "niacinamide", "moisturizer"],
                      pm_days={"glycolic": [0, 2], "retinol": [0, 2], "niacinamide": [0]})
    result = score(advanced, routine, catalog)
    conflicts = [i for i in result.issues if i.code == "retinoid_aha"]
    assert len(conflicts) == 1 and conflicts[0].days == [0, 2]
    assert criterion(result, "conflicts").score == 65  # one 35-point penalty, not two


def test_morning_conflict_suggests_moving_to_evening(advanced, catalog):
    routine = Routine(am=["cleanser", "vitc", "retinol", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    result = score(advanced, routine, catalog)
    assert issue(result, "retinoid_vitc").fix.move_to_pm == ["retinol"]
    assert issue(result, "retinoid_am").fix.move_to_pm == ["retinol"]


# ---------------------------------------------------------------- active nights per week


def test_daily_retinoid_too_much_for_a_beginner(catalog):
    beginner = Profile(skin_type="normal", experience="beginner")
    result = score(beginner, Routine(am=AM, pm=["cleanser", "retinol", "moisturizer"]), catalog)
    found = issue(result, "too_many_active_nights")
    assert found.severity == "warning"
    assert found.fix.pm_days == {"retinol": [0, 2, 4]}

    cycled = score(beginner, Routine(am=AM, pm=["cleanser", "retinol", "moisturizer"], pm_days=found.fix.pm_days), catalog)
    assert "too_many_active_nights" not in codes(cycled)
    assert criterion(cycled, "irritation").score > criterion(result, "irritation").score


def test_active_night_allowance_depends_on_profile(catalog):
    routine = Routine(am=AM, pm=["cleanser", "retinol", "moisturizer"])
    assert "too_many_active_nights" not in codes(score(Profile(skin_type="normal", experience="advanced"), routine, catalog))
    intermediate = score(Profile(skin_type="normal", experience="intermediate"), routine, catalog)
    assert issue(intermediate, "too_many_active_nights").severity == "info"  # 7 nights vs 5 allowed


def test_cycling_plan_puts_exfoliant_and_retinoid_on_separate_nights(catalog):
    profile = Profile(skin_type="normal", experience="intermediate", sensitivity="high")  # 3 nights allowed
    result = score(profile, Routine(am=AM, pm=BASE_PM), catalog)
    plan = issue(result, "too_many_active_nights").fix.pm_days
    assert plan == {"glycolic": [0, 4], "retinol": [2]}
    after = score(profile, Routine(am=AM, pm=BASE_PM, pm_days=plan), catalog)
    assert not codes(after) & {"retinoid_aha", "too_many_active_nights"}


# ---------------------------------------------------------------- completeness per night


def test_night_without_any_product(advanced, catalog):
    routine = Routine(am=AM, pm=["cleanser", "moisturizer"], pm_days={"cleanser": [0, 1, 2, 3, 4, 5], "moisturizer": [0, 1, 2, 3, 4, 5]})
    found = issue(score(advanced, routine, catalog), "empty_night")
    assert found.days == [6] and "tối cn" in found.message.lower()


def test_moisturizer_missing_only_some_nights(advanced, catalog):
    routine = Routine(am=AM, pm=["cleanser", "moisturizer"], pm_days={"moisturizer": [0, 1, 2, 3, 4]})
    found = issue(score(advanced, routine, catalog), "missing_moisturizer")
    assert found.session == "pm" and found.days == [5, 6]


def test_no_schedule_behaves_like_before(oily_profile, catalog, basic_routine):
    result = score(oily_profile, basic_routine, catalog)
    assert all(i.days == [] for i in result.issues)
    assert criterion(result, "completeness").score == 100


def test_irritation_overload_at_night_offers_a_split(catalog):
    profile = Profile(skin_type="normal", experience="beginner", sensitivity="medium")
    result = score(profile, Routine(am=AM, pm=BASE_PM), catalog)
    fix = issue(result, "irritation_overload").fix
    assert fix is not None and set(fix.pm_days) == {"glycolic", "retinol"}
