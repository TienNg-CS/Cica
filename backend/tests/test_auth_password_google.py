import dataclasses
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from app import auth, main
from tests.conftest import register_and_verify, request_password_code


def register(client, email="an@example.com", password="matkhau123"):
    return register_and_verify(client, email=email, password=password)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def login(client, email="an@example.com", password="matkhau123"):
    return client.post("/auth/login", json={"email": email, "password": password})


# ---------------------------------------------------------------- change password


def test_change_password_keeps_this_device_and_signs_out_others(client):
    phone = register(client).json()["token"]
    laptop = login(client).json()["token"]

    # Wrong current password is rejected already when requesting the verification code.
    wrong_req = client.post(
        "/auth/change-password/request-code",
        headers=bearer(phone),
        json={"current_password": "sai-mat-khau"},
    )
    assert wrong_req.status_code == 400

    code = request_password_code(client, bearer(phone), current_password="matkhau123")
    wrong_code = client.post(
        "/auth/change-password",
        headers=bearer(phone),
        json={"current_password": "matkhau123", "new_password": "matkhaumoi1", "code": "000000"},
    )
    assert wrong_code.status_code == 400

    ok = client.post(
        "/auth/change-password",
        headers=bearer(phone),
        json={"current_password": "matkhau123", "new_password": "matkhaumoi1", "code": code},
    )
    assert ok.status_code == 204
    assert client.get("/auth/me", headers=bearer(phone)).status_code == 200
    assert client.get("/auth/me", headers=bearer(laptop)).status_code == 401
    assert login(client).status_code == 401
    assert login(client, password="matkhaumoi1").status_code == 200


def test_change_password_validation(client):
    token = register(client).json()["token"]
    short = client.post("/auth/change-password", headers=bearer(token),
                        json={"current_password": "matkhau123", "new_password": "ngan", "code": "123456"})
    assert short.status_code == 422
    client.cookies.clear()  # sign-up also set the session cookie; this checks a request with neither
    assert client.post("/auth/change-password", json={"new_password": "matkhaumoi1", "code": "123456"}).status_code == 401


# ---------------------------------------------------------------- forgot / reset password


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(main.mailer, "send_password_reset", lambda to, link, minutes, *rest: sent.append((to, link)))
    return sent


def token_from(link: str) -> str:
    return parse_qs(urlparse(link).query)["token"][0]


def test_forgot_password_answers_the_same_for_unknown_emails(client, outbox):
    register(client)
    known = client.post("/auth/forgot-password", json={"email": "AN@example.com"})
    unknown = client.post("/auth/forgot-password", json={"email": "ai@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [to for to, _ in outbox] == ["an@example.com"]
    assert outbox[0][1].startswith("http://localhost:3000/reset-password?token=")


def test_reset_password_flow(client, outbox):
    old_session = register(client).json()["token"]
    client.post("/auth/forgot-password", json={"email": "an@example.com"})
    token = token_from(outbox[-1][1])

    assert client.post("/auth/reset-password", json={"token": token, "new_password": "ngan"}).status_code == 422
    assert client.post("/auth/reset-password", json={"token": token, "new_password": "matkhaumoi1"}).status_code == 204

    assert client.get("/auth/me", headers=bearer(old_session)).status_code == 401  # signed out everywhere
    assert login(client).status_code == 401
    assert login(client, password="matkhaumoi1").status_code == 200
    # single use
    reused = client.post("/auth/reset-password", json={"token": token, "new_password": "matkhaumoi2"})
    assert reused.status_code == 400


def test_only_the_newest_reset_link_works(client, outbox):
    register(client)
    client.post("/auth/forgot-password", json={"email": "an@example.com"})
    client.post("/auth/forgot-password", json={"email": "an@example.com"})
    first, second = token_from(outbox[0][1]), token_from(outbox[1][1])
    assert client.post("/auth/reset-password", json={"token": first, "new_password": "matkhaumoi1"}).status_code == 400
    assert client.post("/auth/reset-password", json={"token": second, "new_password": "matkhaumoi1"}).status_code == 204


def test_expired_reset_link(client, outbox, monkeypatch):
    register(client)
    monkeypatch.setattr(auth, "RESET_TTL", timedelta(minutes=-1))
    client.post("/auth/forgot-password", json={"email": "an@example.com"})
    response = client.post("/auth/reset-password", json={"token": token_from(outbox[-1][1]), "new_password": "matkhaumoi1"})
    assert response.status_code == 400
    assert "hết hạn" in response.json()["detail"]


def test_bogus_reset_token(client):
    response = client.post("/auth/reset-password", json={"token": "x" * 40, "new_password": "matkhaumoi1"})
    assert response.status_code == 400


# ---------------------------------------------------------------- Google sign-in


@pytest.fixture
def google(monkeypatch):
    """Pretend Google verified a token; the claims are taken from the credential string 'sub|email|verified'."""
    monkeypatch.setattr(auth, "settings", dataclasses.replace(auth.settings, google_client_id="test-client"))
    monkeypatch.setattr(main, "settings", dataclasses.replace(main.settings, google_client_id="test-client"))

    def fake_verify(credential: str) -> dict:
        if credential.startswith("bad"):
            raise ValueError("invalid token")
        sub, email, verified = credential.split("|")
        return {"sub": sub, "email": email, "email_verified": verified == "yes"}

    monkeypatch.setattr(auth, "verify_google_credential", fake_verify)


def google_login(client, credential):
    return client.post("/auth/google", json={"credential": credential})


def test_google_creates_account_without_password(client, google):
    response = google_login(client, "sub-123|moi@gmail.com|yes")
    assert response.status_code == 200
    user = response.json()["user"]
    assert user["email"] == "moi@gmail.com"
    assert user["has_google"] is True and user["has_password"] is False

    # No password to log in with yet...
    assert login(client, email="moi@gmail.com", password="!").status_code in (401, 422)
    # ...but one can be set without a current password (after email OTP confirmation).
    token = response.json()["token"]
    code = request_password_code(client, bearer(token))
    set_pw = client.post("/auth/change-password", headers=bearer(token), json={"new_password": "matkhau123", "code": code})
    assert set_pw.status_code == 204
    assert login(client, email="moi@gmail.com").status_code == 200


def test_google_links_to_existing_email_account(client, google):
    register(client)
    response = google_login(client, "sub-456|an@example.com|yes")
    assert response.status_code == 200
    user = response.json()["user"]
    assert user["has_password"] is True and user["has_google"] is True
    # Same account again by Google id
    again = google_login(client, "sub-456|an@example.com|yes")
    assert again.json()["user"]["id"] == user["id"]


def test_google_rejects_unverified_and_invalid_tokens(client, google):
    assert google_login(client, "sub-1|x@gmail.com|no").status_code == 401
    assert google_login(client, "bad-token-xxxxxxxx").status_code == 401


def test_google_disabled_without_client_id(client, monkeypatch):
    # Independent of any GOOGLE_CLIENT_ID in the developer's backend/.env
    monkeypatch.setattr(auth, "settings", dataclasses.replace(auth.settings, google_client_id=""))
    monkeypatch.setattr(main, "settings", dataclasses.replace(main.settings, google_client_id=""))
    assert client.get("/auth/config").json() == {"google_client_id": None}
    assert google_login(client, "sub-1|x@gmail.com|yes").status_code == 503


def test_auth_config_exposes_client_id(client, google):
    assert client.get("/auth/config").json() == {"google_client_id": "test-client"}


def test_google_setup_problems_are_explained(client, google, monkeypatch):
    def unavailable(credential):
        raise auth.GoogleSetupError("Máy chủ không kết nối được tới Google để kiểm tra đăng nhập.")

    monkeypatch.setattr(auth, "verify_google_credential", unavailable)
    response = google_login(client, "sub-1|x@gmail.com|yes")
    assert response.status_code == 503
    assert "không kết nối được tới Google" in response.json()["detail"]


def test_google_wrong_audience_is_explained(client, google, monkeypatch):
    def wrong_audience(credential):
        raise ValueError("Token has wrong audience abc, expected one of ['test-client']")

    monkeypatch.setattr(auth, "verify_google_credential", wrong_audience)
    response = google_login(client, "sub-1|x@gmail.com|yes")
    assert response.status_code == 401
    assert "Client ID" in response.json()["detail"]


def test_real_verifier_rejects_garbage_token(monkeypatch):
    # Runs the real google-auth code path (no network needed: the token fails to parse first).
    monkeypatch.setattr(auth, "settings", dataclasses.replace(auth.settings, google_client_id="test-client"))
    with pytest.raises(ValueError):
        auth.verify_google_credential("not-a-jwt-token")
