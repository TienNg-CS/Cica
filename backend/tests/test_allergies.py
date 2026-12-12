import pytest
from pydantic import ValidationError

from app.i18n import use_lang
from app.models import ActiveClass, AllergenGroup, Product, Profile, Routine
from app.scoring import score
from app.scoring.allergens import Avoid, find

from .conftest import make_product


def profile(**extra) -> Profile:
    return Profile(**{"skin_type": "normal", **extra})


@pytest.mark.parametrize(
    "group, inci, hit",
    [
        ("paraben", "Methylparaben", True),
        ("isothiazolinone", "Methylchloroisothiazolinone", True),
        ("formaldehyde_releaser", "DMDM Hydantoin", True),
        ("lanolin", "Lanolin Alcohol", True),
        ("propylene_glycol", "Propylene Glycol", True),
        ("propylene_glycol", "Dipropylene Glycol", False),
        ("sulfate", "Sodium Laureth Sulfate", True),
        ("sulfate", "Magnesium Sulfate", False),
        ("essential_oil", "Lavandula Angustifolia (Lavender) Oil", True),
        ("drying_alcohol", "Alcohol Denat.", True),
        ("drying_alcohol", "Cetearyl Alcohol", False),
        ("chemical_uv_filter", "Ethylhexyl Methoxycinnamate", True),
        ("chemical_uv_filter", "Zinc Oxide", False),
    ],
)
def test_allergen_groups(group, inci, hit):
    avoid = Avoid.build([AllergenGroup(group)])
    assert bool(avoid.reasons(inci)) is hit


def test_actives_and_typed_ingredients():
    p = make_product("p", "serum", ["Aqua", "Niacinamide", "Lanolin", "Glycerin"], actives=[{"name": "retinoid"}])
    hits = find(p, Avoid.build([], [ActiveClass.niacinamide, ActiveClass.retinoid], ["lanolin", "  GLYCERIN "]))
    labels = {h.label for h in hits}
    assert {"Niacinamide", "Retinoid", "lanolin", "GLYCERIN"} <= labels
    assert not find(p, Avoid.build([], [], ["xy"]))  # too short to match safely


def test_profile_cleans_typed_names():
    p = profile(avoid_ingredients=["  lanolin ", "Lanolin", "ab", "Methyl  paraben"])
    assert p.avoid_ingredients == ["lanolin", "Methyl paraben"]
    with pytest.raises(ValidationError):
        profile(avoid_ingredients=[f"ingredient {i}" for i in range(31)])


def test_old_profiles_still_load():
    p = Profile.model_validate({"skin_type": "dry", "avoid_fragrance": True})
    assert p.allergens == [] and p.avoid_actives == [] and p.avoid_ingredients == []


def test_allergen_in_routine_is_a_danger_with_remove_fix(catalog):
    routine = Routine(am=["cleanser", "moisturizer", "sunscreen"], pm=["cleanser", "moisturizer"])
    base = score(profile(), routine, catalog)
    hurt = score(profile(avoid_actives=["ceramide"]), routine, catalog)
    issue = next(i for i in hurt.issues if i.code == "allergen")
    assert issue.severity == "danger" and issue.product_ids == ["moisturizer"]
    assert issue.fix and issue.fix.remove == ["moisturizer"]
    assert hurt.total < base.total and hurt.total <= 69
    fit = next(p for p in hurt.products if p.product_id == "moisturizer").criteria[0]
    assert fit.score < 50 and any("Ceramide" in r for r in fit.reasons)
    with use_lang("en"):
        en = score(profile(avoid_actives=["ceramide"]), routine, catalog)
    assert "allergy/avoid list" in next(i for i in en.issues if i.code == "allergen").message


def test_avoided_fragrance_in_routine_is_a_danger_too(catalog):
    # The quiz lists "Hương liệu" next to the allergen groups, so it must warn like them.
    routine = Routine(am=["cleanser", "fragrant-cream", "sunscreen"], pm=["cleanser", "moisturizer"])
    assert not any(i.code == "allergen" for i in score(profile(), routine, catalog).issues)
    hurt = score(profile(avoid_fragrance=True), routine, catalog)
    issue = next(i for i in hurt.issues if i.code == "allergen")
    assert issue.severity == "danger" and issue.product_ids == ["fragrant-cream"]
    assert issue.fix and issue.fix.remove == ["fragrant-cream"]
    assert "Hương liệu" in issue.message


def test_catalog_filters_out_allergens(client):
    all_res = client.get("/products", params={"limit": 100}).json()
    safe_res = client.get("/products", params={"limit": 100, "allergen": ["paraben"], "avoid_active": ["niacinamide"],
                                              "avoid_ingredient": ["lanolin"]}).json()
    safe = safe_res["items"]
    assert 0 < safe_res["total"] < all_res["total"]
    assert all("niacinamide" not in p["active_classes"] for p in safe)
    assert all(not any("paraben" in i.lower() or "lanolin" in i.lower() for i in p["ingredients"]) for p in safe)


def test_ingredient_explanations_mark_allergens(client):
    d = client.get("/products/cerave-foaming-cleanser/ingredients", params={"avoid_active": "niacinamide"}).json()
    marked = [i for i in d["ingredient_details"] if "allergen" in i["flags"]]
    assert [i["name"] for i in marked] == ["Niacinamide"] and "dị ứng" in marked[0]["notes"][0]
    plain = client.get("/products/cerave-foaming-cleanser/ingredients").json()
    assert not any("allergen" in i["flags"] for i in plain["ingredient_details"])


def test_meta_lists_allergen_groups(client):
    groups = client.get("/meta").json()["allergens"]
    assert {g["value"] for g in groups} == {g.value for g in AllergenGroup}
    assert client.get("/meta?lang=en").json()["allergens"][2]["label"] == "Parabens"


def test_profile_saved_with_allergies(client):
    from tests.conftest import register_and_verify

    token = register_and_verify(client, email="allergy@example.com").json()["token"]
    body = {"skin_type": "dry", "allergens": ["lanolin"], "avoid_actives": ["retinoid"], "avoid_ingredients": ["Shea"]}
    saved = client.put("/me/profile", json=body, headers={"Authorization": f"Bearer {token}"}).json()
    assert saved["allergens"] == ["lanolin"] and saved["avoid_ingredients"] == ["Shea"]
    state = client.get("/me/state", headers={"Authorization": f"Bearer {token}"}).json()
    assert state["profile"]["avoid_actives"] == ["retinoid"]
