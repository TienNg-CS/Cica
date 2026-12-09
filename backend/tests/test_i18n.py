import re

import pytest

from app.i18n import parse, use_lang
from app.models import Profile, Routine
from app.scoring import score

VIETNAMESE = re.compile(r"[ăâđêôơưàáạảãằắặẳẵầấậẩẫèéẹẻẽềếệểễìíịỉĩòóọỏõồốộổỗờớợởỡùúụủũừứựửữỳýỵỷỹ]", re.I)


@pytest.mark.parametrize(
    "query, header, expected",
    [
        (None, None, "vi"),
        ("en", "vi", "en"),
        ("xx", "en-US,en;q=0.9", "en"),
        (None, "fr-FR,fr;q=0.9,en;q=0.8,vi;q=0.7", "en"),
        (None, "vi-VN,vi;q=0.9,en;q=0.8", "vi"),
        (None, "en;q=0.2,vi;q=0.9", "vi"),
        (None, "de", "vi"),
    ],
)
def test_parse_language(query, header, expected):
    assert parse(query, header) == expected


def test_meta_follows_accept_language(client):
    vi = client.get("/meta").json()
    en = client.get("/meta", headers={"Accept-Language": "en"}).json()
    assert vi["concerns"][0]["label"] == "Mụn" and en["concerns"][0]["label"] == "Acne"
    assert [o["value"] for o in vi["concerns"]] == [o["value"] for o in en["concerns"]]
    assert en["days"][0]["label"] == "Mon" and not VIETNAMESE.search(en["disclaimer"])
    assert client.get("/meta?lang=en").json()["skin_types"][0]["label"] == "Oily skin"
    res = client.get("/meta", headers={"Accept-Language": "en"})
    assert res.headers["content-language"] == "en"


def test_errors_are_translated(client):
    assert client.get("/products/nope", headers={"Accept-Language": "en"}).json()["detail"] == "Product not found"
    assert client.get("/products/nope").json()["detail"] == "Không tìm thấy sản phẩm"
    bad = client.post("/auth/register", json={"email": "x@example.com", "password": "1"}, headers={"Accept-Language": "en"})
    assert "at least" in bad.text


def test_ingredient_explanations_in_english(client):
    d = client.get("/products/cerave-foaming-cleanser/ingredients", headers={"Accept-Language": "en"}).json()
    for i in d["ingredient_details"]:
        assert not VIETNAMESE.search(i["description"] + i["role_label"] + " ".join(i["notes"])), i
    assert d["roles"]["humectant"] == "Humectant"


def _all_text(result) -> str:
    parts = [result.grade]
    for c in result.criteria:
        parts += [c.label, *c.reasons]
    for i in result.issues:
        parts.append(i.message)
        if i.fix:
            parts.append(i.fix.label)
    for p in result.products:
        for c in p.criteria:
            parts += [c.label, *c.reasons]
    return "\n".join(parts)


ROUTINES = [
    ({"am": ["retinol", "glycolic"], "pm": ["retinol", "glycolic", "bha"]}, {}),
    ({"am": ["moisturizer", "cleanser"], "pm": []}, {"budget_vnd": 100_000, "concerns": ["acne", "aging"]}),
    ({"am": ["cleanser", "sunscreen", "moisturizer"], "pm": ["remover", "cleanser", "retinol", "moisturizer", "sunscreen"]},
     {"sensitivity": "high", "avoid_fragrance": True}),
]


@pytest.mark.parametrize("routine, extra", ROUTINES)
def test_scoring_text_has_no_vietnamese_in_english(catalog, routine, extra):
    profile = Profile(**{"skin_type": "dry", "sensitivity": "medium", "experience": "beginner", **extra})
    with use_lang("en"):
        en = score(profile, Routine(**routine), catalog)
    vi = score(profile, Routine(**routine), catalog)
    text = _all_text(en)
    assert not VIETNAMESE.search(text), VIETNAMESE.search(text) and text
    # Same numbers either way; only the words change.
    assert en.total == vi.total and [i.code for i in en.issues] == [i.code for i in vi.issues]
    assert _all_text(vi) != text


def test_score_endpoint_in_english(client):
    body = {"profile": {"skin_type": "oily"}, "routine": {"am": ["cerave-foaming-cleanser"], "pm": []}}
    res = client.post("/score", json=body, headers={"Accept-Language": "en"}).json()
    assert not VIETNAMESE.search(" ".join(i["message"] for i in res["issues"]))
