"""Outgoing mail: Brevo over HTTPS when BREVO_API_KEY is set, SMTP otherwise, the log without either."""

import dataclasses

import httpx

from app import mailer


class _Resp:
    def __init__(self, status_code: int, text: str = ""):
        self.status_code = status_code
        self.text = text


def _use(monkeypatch, **changes):
    monkeypatch.setattr(mailer, "settings", dataclasses.replace(mailer.settings, **changes))


def test_brevo_used_when_key_set(monkeypatch):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, json, headers))
        return _Resp(201, '{"messageId":"x"}')

    _use(monkeypatch, brevo_api_key="test-key", smtp_from="SkinRoutine <team@example.com>", smtp_host="smtp.example.com")
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(mailer.smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(AssertionError("SMTP must not be used")))

    mailer.send("user@example.com", "Mã xác minh", "123456")

    assert len(calls) == 1
    url, payload, headers = calls[0]
    assert url == mailer.BREVO_URL
    assert headers["api-key"] == "test-key"
    assert payload == {
        "sender": {"email": "team@example.com", "name": "SkinRoutine"},
        "to": [{"email": "user@example.com"}],
        "subject": "Mã xác minh",
        "textContent": "123456",
    }


def test_brevo_refusal_is_logged_not_raised(monkeypatch, caplog):
    _use(monkeypatch, brevo_api_key="test-key", smtp_from="team@example.com")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(400, '{"message":"sender not valid"}'))

    mailer.send("user@example.com", "s", "b")

    assert "sender not valid" in caplog.text
    assert "test-key" not in caplog.text


def test_brevo_network_error_is_logged_not_raised(monkeypatch, caplog):
    def boom(*a, **k):
        raise httpx.ConnectError("down")

    _use(monkeypatch, brevo_api_key="test-key", smtp_from="team@example.com")
    monkeypatch.setattr(httpx, "post", boom)

    mailer.send("user@example.com", "s", "b")

    assert "Could not send email" in caplog.text


def test_without_brevo_or_smtp_prints_to_log(monkeypatch, capsys):
    _use(monkeypatch, brevo_api_key="", smtp_host="")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no HTTP call expected")))

    mailer.send("user@example.com", "Subject here", "Body here")

    assert "Body here" in capsys.readouterr().out
