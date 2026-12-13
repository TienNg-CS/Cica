"""OpenRouter calls must survive models that refuse reasoning effort "none"
and must not return answers cut off by hidden reasoning tokens."""
import dataclasses

import httpx

from app.ai import service


class _Resp:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload


class _Client:
    def __init__(self, responses):
        self.responses = list(responses)
        self.bodies = []

    def post(self, url, json, headers, timeout):
        self.bodies.append(json)
        return self.responses.pop(0)


def _ok(content, finish="stop"):
    return _Resp(200, {"choices": [{"message": {"content": content}, "finish_reason": finish}]})


def _with_key(monkeypatch):
    monkeypatch.setattr(service, "settings", dataclasses.replace(service.settings, openrouter_api_key="k"))


def test_retries_with_low_effort_when_none_is_rejected(monkeypatch):
    _with_key(monkeypatch)
    client = _Client([_Resp(400), _ok("Chào cậu! Cậu muốn hỏi gì về skincare?")])
    out = service._openrouter_chat("sys", "hi", max_tokens=260, client=client)
    assert out == "Chào cậu! Cậu muốn hỏi gì về skincare?"
    assert client.bodies[0]["reasoning"]["effort"] == "none"
    assert client.bodies[1]["reasoning"]["effort"] == "low"
    assert all(b["max_tokens"] > 260 for b in client.bodies)


def test_truncated_answer_is_discarded(monkeypatch):
    _with_key(monkeypatch)
    client = _Client([_ok("Hey again! What skincare question or product is", finish="length")])
    assert service._openrouter_chat("sys", "hi", client=client) is None


class _StreamResp:
    def __init__(self, status, lines=()):
        self.status_code = status
        self._lines = lines

    def iter_lines(self):
        return iter(self._lines)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _StreamClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.bodies = []

    def stream(self, method, url, json, headers, timeout):
        self.bodies.append(json)
        return self.responses.pop(0)


def test_stream_retries_and_reports_finish_reason(monkeypatch):
    _with_key(monkeypatch)
    lines = [
        'data: {"choices":[{"delta":{"content":"Chào "}}]}',
        'data: {"choices":[{"delta":{"content":"cậu!"},"finish_reason":"stop"}]}',
        "data: [DONE]",
    ]
    client = _StreamClient([_StreamResp(400), _StreamResp(200, lines)])
    meta: dict = {}
    toks = list(service._openrouter_chat_stream([{"role": "user", "content": "hi"}], client=client, meta=meta))
    assert "".join(toks) == "Chào cậu!"
    assert meta["finish_reason"] == "stop"
    assert client.bodies[1]["reasoning"]["effort"] == "low"
