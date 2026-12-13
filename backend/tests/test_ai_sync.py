"""The assistant's product suggestions judge skin fit exactly like the routine builder."""

from app.ai.products_tool import _score_product_fit
from app.models import Profile
from app.scoring import analyze
from app.scoring.scorer import fit_details

from .conftest import make_product

BALM = make_product("b", "moisturizer", ["Aqua", "Butyrospermum Parkii Butter"], texture="balm")
GEL = make_product("g", "moisturizer", ["Aqua", "Glycerin"], texture="gel")


def _ai(product, profile):
    return _score_product_fit(product, analyze(product), profile, lang="vi")


def test_ai_and_builder_give_the_same_skin_fit_reasons():
    for weather in ("hot_humid", "cold_dry", "ac_office"):
        for makeup in ("none", "heavy"):
            profile = Profile(skin_type="oily", weather=weather, makeup=makeup)
            for product in (BALM, GEL):
                _, notes = fit_details(analyze(product), profile)
                _, reasons, warnings = _ai(product, profile)
                builder = {r for _, r in notes}
                assert set(reasons + warnings) <= builder | {"Bảng thành phần sạch, ít nguy cơ kích ứng"}


def test_climate_changes_the_assistant_ranking_like_the_builder():
    humid = Profile(skin_type="normal", weather="hot_humid")
    cold = Profile(skin_type="normal", weather="cold_dry")
    assert _ai(GEL, humid)[0] > _ai(BALM, humid)[0]
    assert _ai(BALM, cold)[0] > _ai(BALM, humid)[0]
    assert any("nóng ẩm" in w for w in _ai(BALM, humid)[2])


def test_the_assistant_analyses_every_catalog_product_like_the_builder():
    # The assistant caches analyses; the cache must not drop what the analysis reads (name,
    # category, texture), or patches, peeling gels, oils and sunscreens are missed in chat.
    from app.ai.products_tool import _analyze_cached
    from app.repository import load_seed

    for p in load_seed():
        assert _analyze_cached(p).actives == analyze(p).actives, p.id


def test_every_active_of_the_55_table_is_known_to_the_builder():
    # #1-#55 of the AI advisor's table each have an active class, the same in the solver and in
    # product search, so the builder, the catalog and the assistant speak about the same actives.
    import csv
    from pathlib import Path

    from app.ai.products_tool import SOLVER_ID_TO_ACTIVE_CLASS
    from app.ai.solver import ACTIVE_ID_TO_CLASS

    path = Path(__file__).resolve().parents[1] / "app" / "ai" / "data" / "metadata_55_hoat_chat.csv"
    ids = [int(row["ID"]) for row in csv.DictReader(open(path, encoding="utf-8-sig"))]
    assert len(ids) == 55
    missing = [i for i in ids if i not in ACTIVE_ID_TO_CLASS]
    assert missing == [], missing
    assert all(ACTIVE_ID_TO_CLASS[i] == SOLVER_ID_TO_ACTIVE_CLASS[i] for i in ids)


def test_the_builder_flags_every_pair_the_interaction_matrix_flags():
    # One source for conflicts: every "X" / "!" pair of the AI advisor's 55x55 matrix is a builder
    # conflict between two leave-on products in one session, with the matching severity.
    from app.models import Routine
    from app.scoring import rules, score

    def serum(pid, cls):
        # The matrix's peptide rows are about copper peptides (rules.conflict_classes).
        extra = ["Copper Tripeptide-1"] if cls.value == "peptide" else []
        return make_product(pid, "serum", ["Aqua", "Glycerin", *extra], actives=[{"name": cls.value, "percent": 5}])

    base = {p.id: p for p in (
        make_product("cl", "cleanser", ["Aqua", "Cocamidopropyl Betaine"]),
        make_product("mo", "moisturizer", ["Aqua", "Glycerin", "Ceramide NP"]),
    )}
    checked = 0
    for key, (level, _row) in rules.class_levels().items():
        if level == rules.LEVEL_GOOD:
            continue
        classes = sorted(key, key=lambda c: c.value) * (2 if len(key) == 1 else 1)
        a, b = serum("a", classes[0]), serum("b", classes[1])
        if analyze(a).rinse_off or analyze(b).rinse_off:
            continue  # wash-off steps (peeling gels) are judged by the irritation criterion instead
        result = score(Profile(skin_type="normal"), Routine(pm=["cl", "a", "b", "mo"]), {**base, "a": a, "b": b})
        found = [i for i in result.issues if set(i.product_ids or []) >= {"a", "b"} and i.session == "pm"
                 and (i.code in rules.LEGACY_CODES or i.code.startswith("conflict_") or i.code == "duplicate_active")]
        assert found, (level, sorted(c.value for c in key))
        expected = rules.LEVEL_SEVERITY[level]
        assert any(i.severity == expected for i in found), (level, sorted(c.value for c in key), found)
        checked += 1
    assert checked >= 70
