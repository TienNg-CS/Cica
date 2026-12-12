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
