import base64
import dataclasses

import pytest

from app import label_reads, main
from app.label_reader import LabelDraft, LabelReadError

JPEG = b"\xff\xd8\xff" + b"\x00" * 100
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 100
DRAFT = LabelDraft(
    is_skincare_product=True,
    english_label=True,
    name="Niacinamide 10%",
    brand="Brand",
    category="serum",
    texture=None,
    size=None,
    skin_types=[],
    ingredients=["Aqua", "Niacinamide"],
    actives=[{"name": "niacinamide", "percent": 10}, {"name": "retinoid", "percent": 1}],
    warnings=[],
)


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


IMG = {"media_type": "image/jpeg", "data": b64(JPEG)}
BODY = {"front": IMG, "back": IMG}


def register(client, email="an@example.com"):
    from tests.conftest import register_and_verify

    return register_and_verify(client, email=email).json()["token"]


def auth(token, lang=None):
    headers = {"Authorization": f"Bearer {token}"}
    if lang:
        headers["Accept-Language"] = lang
    return headers


class FakeReader:
    def __init__(self):
        self.calls = 0
        self.error = False

    def __call__(self, front, back, *, lang, client=None):
        self.calls += 1
        if self.error:
            raise LabelReadError("boom")
        return DRAFT


def configure(monkeypatch, **changes):
    for module in (main, label_reads):
        monkeypatch.setattr(module, "settings", dataclasses.replace(module.settings, **changes))


@pytest.fixture
def reader(monkeypatch):
    fake = FakeReader()
    monkeypatch.setattr(main, "read_label", fake)
    configure(monkeypatch, openrouter_api_key="k", label_reads_per_day=20, label_reads_global_per_day=200)
    return fake


@pytest.fixture
def disabled(monkeypatch):
    fake = FakeReader()
    monkeypatch.setattr(main, "read_label", fake)
    configure(monkeypatch, openrouter_api_key="")
    return fake


def read(client, token, body=BODY, lang=None):
    return client.post("/me/products/read-label", json=body, headers=auth(token, lang))


def test_meta_flag_off(client, disabled):
    assert client.get("/meta").json()["label_reader_enabled"] is False


def test_meta_flag_on(client, reader):
    assert client.get("/meta").json()["label_reader_enabled"] is True


def test_disabled_returns_503(client, disabled):
    r = read(client, register(client))
    assert r.status_code == 503 and isinstance(r.json()["detail"], str)
    assert disabled.calls == 0


def test_reads_label(client, reader):
    token = register(client)
    r = read(client, token)
    assert r.status_code == 200
    body = r.json()
    assert body["draft"]["ingredients"] == ["Aqua", "Niacinamide"]
    assert body["draft"]["actives"] == [{"name": "niacinamide", "percent": 10.0}]
    assert "niacinamide" in body["active_classes"] and body["flags"] == []
    assert reader.calls == 1
    assert client.get("/me/products", headers=auth(token)).json() == []


@pytest.mark.parametrize("image, status", [
    ({"media_type": "image/gif", "data": b64(JPEG)}, 415),
    ({"media_type": "image/jpeg", "data": "%%%"}, 400),
    ({"media_type": "image/jpeg", "data": ""}, 400),
    ({"media_type": "image/jpeg", "data": b64(PNG)}, 400),
    ({"media_type": "image/webp", "data": b64(b"RIFF" + b"\x00" * 100)}, 400),
    ({"media_type": "image/jpeg", "data": b64(b"\xff\xd8\xff" + b"\x00" * (4 * 1024 * 1024 - 2))}, 413),
])
def test_rejects_bad_images(client, reader, monkeypatch, image, status):
    configure(monkeypatch, openrouter_api_key="k", label_reads_per_day=1)
    token = register(client)
    assert read(client, token, {"front": IMG, "back": image}).status_code == status
    assert reader.calls == 0
    # Nothing was counted, so the single read of the day is still there.
    assert read(client, token).status_code == 200


def test_accepts_png_and_webp(client, reader):
    body = {"front": {"media_type": "image/png", "data": b64(PNG)}, "back": {"media_type": "image/webp", "data": b64(WEBP)}}
    assert read(client, register(client), body).status_code == 200


def test_quota_per_user(client, reader, monkeypatch):
    configure(monkeypatch, openrouter_api_key="k", label_reads_per_day=2)
    a = register(client, "a@example.com")
    assert read(client, a).status_code == 200
    assert read(client, a).status_code == 200
    blocked = read(client, a)
    assert blocked.status_code == 429 and isinstance(blocked.json()["detail"], str)
    assert reader.calls == 2
    assert read(client, register(client, "b@example.com")).status_code == 200


def test_quota_global(client, reader, monkeypatch):
    configure(monkeypatch, openrouter_api_key="k", label_reads_per_day=10, label_reads_global_per_day=2)
    a = register(client, "a@example.com")
    assert read(client, a).status_code == 200
    assert read(client, a).status_code == 200
    assert read(client, register(client, "b@example.com")).status_code == 429


def test_ai_failure_returns_502_and_counts(client, reader, monkeypatch):
    configure(monkeypatch, openrouter_api_key="k", label_reads_per_day=1)
    reader.error = True
    token = register(client)
    failed = read(client, token)
    assert failed.status_code == 502 and isinstance(failed.json()["detail"], str)
    assert read(client, token).status_code == 429


def test_requires_sign_in(client, reader):
    assert client.post("/me/products/read-label", json=BODY).status_code == 401


def test_english_detail(client, reader):
    reader.error = True
    r = read(client, register(client), lang="en")
    assert r.json()["detail"].startswith("Could not read")
