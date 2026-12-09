import base64
import dataclasses
import json

import httpx
import pytest

from app import label_reader
from app.label_reader import LabelImage, LabelReadError, read_label, response_schema, system_prompt
from app.models import Category

FRONT = LabelImage(b"\xff\xd8\xff front", "image/jpeg")
BACK = LabelImage(b"\x89PNG\r\n\x1a\n back", "image/png")
GOOD = {
    "is_skincare_product": True,
    "english_label": True,
    "name": "Niacinamide 10% + Zinc 1%",
    "brand": "The Ordinary",
    "category": "serum",
    "texture": "liquid",
    "size": "30ml",
    "skin_types": [],
    "ingredients": ["Aqua", "Niacinamide", "1,2-Hexanediol"],
    "actives": [{"name": "niacinamide", "percent": 10}],
    "warnings": [],
}


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setattr(label_reader, "settings", dataclasses.replace(label_reader.settings, openrouter_api_key="test-key"))


def reply(content: str, finish: str = "stop") -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": finish}]}


def client_for(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def read_with(body: dict | str, status: int = 200):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=body) if isinstance(body, dict) else httpx.Response(status, text=body)

    return read_label(FRONT, BACK, lang="vi", client=client_for(handler))


def draft_with(**changes):
    return read_with(reply(json.dumps({**GOOD, **changes})))


def test_sends_both_images_in_order_with_schema():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=reply(json.dumps(GOOD)))

    read_label(FRONT, BACK, lang="en", client=client_for(handler))
    request = seen[0]
    assert str(request.url) == label_reader.OPENROUTER_URL
    assert request.headers["Authorization"] == "Bearer test-key"
    body = json.loads(request.content)
    assert body["model"] == "google/gemini-3.8-flash"
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    system, user = body["messages"]
    assert system["role"] == "system" and user["role"] == "user"
    parts = user["content"]
    assert [p["type"] for p in parts] == ["text", "image_url", "text", "image_url"]
    assert "front" in parts[0]["text"].lower() and "back" in parts[2]["text"].lower()
    first, second = parts[1]["image_url"]["url"], parts[3]["image_url"]["url"]
    assert first.startswith("data:image/jpeg;base64,") and second.startswith("data:image/png;base64,")
    assert base64.b64decode(first.split(",", 1)[1]) == FRONT.data
    assert base64.b64decode(second.split(",", 1)[1]) == BACK.data


def test_only_routes_to_providers_that_honour_the_schema():
    # Without this, OpenRouter may pick a provider that ignores response_format and answers free text.
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=reply(json.dumps(GOOD)))

    read_label(FRONT, BACK, lang="vi", client=client_for(handler))
    assert json.loads(seen[0].content)["provider"] == {"require_parameters": True}


def test_parses_draft():
    draft = draft_with()
    assert draft.ingredients == ["Aqua", "Niacinamide", "1,2-Hexanediol"]
    assert draft.category == Category.serum and draft.actives[0].percent == 10


def test_parses_fenced_json():
    draft = read_with(reply("```json\n" + json.dumps(GOOD) + "\n```"))
    assert draft.ingredients == ["Aqua", "Niacinamide", "1,2-Hexanediol"]


def test_cleans_ingredient_list():
    draft = draft_with(ingredients=["Ingredients: Aqua", " Glycerin ", "", "Parfum."])
    assert draft.ingredients == ["Aqua", "Glycerin", "Parfum"]


def test_caps_lengths():
    draft = draft_with(name="n" * 300, ingredients=[f"I{i}" for i in range(200)] + ["x" * 500], warnings=["w" * 999] * 20)
    assert len(draft.name) == 120
    assert len(draft.ingredients) == 150
    assert len(draft.warnings) == 10 and all(len(w) == 300 for w in draft.warnings)


def test_non_english_label_has_no_ingredients():
    draft = draft_with(english_label=False, ingredients=["물", "글리세린"])
    assert draft.english_label is False and draft.ingredients == []


@pytest.mark.parametrize("make", [
    lambda: read_with({"error": "boom"}, status=500),
    lambda: read_with({"error": {"message": "provider down"}}),
    lambda: read_with(reply(json.dumps(GOOD), finish="length")),
    lambda: read_with(reply("not json")),
    lambda: read_with(reply(json.dumps({k: v for k, v in GOOD.items() if k != "ingredients"}))),
    lambda: read_with("<html>gateway</html>"),
])
def test_errors_raise_label_read_error(make):
    with pytest.raises(LabelReadError):
        make()


def test_network_error_raises_label_read_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    with pytest.raises(LabelReadError):
        read_label(FRONT, BACK, lang="vi", client=client_for(handler))


def test_schema_is_strict():
    schema = response_schema()

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(schema)
    assert "$ref" not in json.dumps(schema) and "$defs" not in json.dumps(schema)
    assert set(schema["properties"]["category"]["enum"]) == {c.value for c in Category} | {None}


def test_prompt_language():
    assert system_prompt("vi").endswith("Write every warning in Vietnamese.")
    assert system_prompt("en").endswith("Write every warning in English.")
    assert "english_label" in system_prompt("vi") and "english_label" in system_prompt("en")


def test_bad_actives_are_dropped_not_fatal():
    draft = draft_with(actives=[
        {"name": "niacinamide", "percent": 10},
        {"name": "retinoid", "percent": 250},
        {"name": "snail_mucin", "percent": 1},
    ])
    assert [(a.name.value, a.percent) for a in draft.actives] == [("niacinamide", 10)]
