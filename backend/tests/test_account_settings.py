from app import main
from app.account import describe_user_agent
from app.db import AuthSessionRow, AvatarRow, UserRow, UserStateRow
from tests.conftest import register_and_verify, request_password_code

CHROME_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SAFARI_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"


def signup(client, email="settings@example.com", ua=CHROME_WIN):
    r = register_and_verify(client, email=email, headers={"User-Agent": ua})
    return r.json()["token"]


def login(client, email="settings@example.com", ua=SAFARI_IPHONE):
    return client.post("/auth/login", json={"email": email, "password": "matkhau123"}, headers={"User-Agent": ua}).json()["token"]


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_describe_user_agent():
    assert describe_user_agent(CHROME_WIN) == ("desktop", "Chrome", "Windows")
    assert describe_user_agent(SAFARI_IPHONE) == ("mobile", "Safari", "iOS")
    edge = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0"
    assert describe_user_agent(edge)[1:] == ("Edge", "macOS")
    tablet = "Mozilla/5.0 (Linux; Android 14; SM-X710) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
    assert describe_user_agent(tablet)[0] == "tablet"
    assert describe_user_agent(None)[0] == "desktop"


def test_device_list_and_revoking(client):
    laptop = signup(client)
    phone = login(client)
    devices = client.get("/me/sessions", headers=bearer(laptop)).json()
    assert len(devices) == 2
    assert devices[0]["current"] and devices[0]["browser"] == "Chrome" and devices[0]["os"] == "Windows"
    other = devices[1]
    assert not other["current"] and other["device"] == "mobile" and len(other["id"]) == 16
    # Sign out the phone from the laptop.
    assert client.delete(f"/me/sessions/{other['id']}", headers=bearer(laptop)).status_code == 204
    assert client.get("/auth/me", headers=bearer(phone)).status_code == 401
    assert client.get("/auth/me", headers=bearer(laptop)).status_code == 200
    assert client.delete("/me/sessions/nope", headers=bearer(laptop)).status_code == 404


def test_revoke_all_other_devices(client):
    laptop = signup(client, "others@example.com")
    phones = [login(client, "others@example.com") for _ in range(3)]
    assert client.post("/me/sessions/revoke-others", headers=bearer(laptop)).json() == {"revoked": 3}
    assert all(client.get("/auth/me", headers=bearer(t)).status_code == 401 for t in phones)
    assert len(client.get("/me/sessions", headers=bearer(laptop)).json()) == 1


def test_cannot_revoke_someone_elses_session(client):
    mine = signup(client, "a@example.com")
    theirs = signup(client, "b@example.com")
    their_id = client.get("/me/sessions", headers=bearer(theirs)).json()[0]["id"]
    assert client.delete(f"/me/sessions/{their_id}", headers=bearer(mine)).status_code == 404
    assert client.get("/auth/me", headers=bearer(theirs)).status_code == 200


def test_preferences_round_trip(client):
    token = signup(client, "prefs@example.com")
    default = client.get("/me/preferences", headers=bearer(token)).json()
    assert default == {"language": None, "theme": "system", "motion": "system", "show_today": True, "security_emails": True}
    new = {"language": "en", "theme": "dark", "motion": "reduce", "show_today": False, "security_emails": False}
    assert client.put("/me/preferences", json=new, headers=bearer(token)).json() == new
    assert client.get("/me/preferences", headers=bearer(token)).json() == new
    assert client.put("/me/preferences", json={**new, "theme": "neon"}, headers=bearer(token)).status_code == 422


def test_password_change_sends_security_email_unless_turned_off(client, monkeypatch):
    sent = []
    monkeypatch.setattr(main.mailer, "send_password_changed", lambda to, lang="vi": sent.append((to, lang)))
    token = signup(client, "notify@example.com")
    code1 = request_password_code(client, bearer(token), current_password="matkhau123")
    body = {"current_password": "matkhau123", "new_password": "matkhau456", "code": code1}
    assert client.post("/auth/change-password", json=body, headers=bearer(token)).status_code == 204
    assert sent == [("notify@example.com", "vi")]
    client.put("/me/preferences", json={"security_emails": False}, headers=bearer(token))
    code2 = request_password_code(client, bearer(token), current_password="matkhau456")
    body = {"current_password": "matkhau456", "new_password": "matkhau789", "code": code2}
    assert client.post("/auth/change-password", json=body, headers={**bearer(token), "Accept-Language": "en"}).status_code == 204
    assert len(sent) == 1


def test_delete_account_removes_everything(client):
    token = signup(client, "bye@example.com")
    client.put("/me/profile", json={"skin_type": "dry"}, headers=bearer(token))
    other = login(client, "bye@example.com")
    bad = client.post("/me/delete", json={"confirm_email": "wrong@example.com", "password": "matkhau123"}, headers=bearer(token))
    assert bad.status_code == 400
    bad = client.post("/me/delete", json={"confirm_email": "bye@example.com", "password": "nope"}, headers=bearer(token))
    assert bad.status_code == 400
    ok = client.post("/me/delete", json={"confirm_email": " BYE@example.com ", "password": "matkhau123"}, headers=bearer(token))
    assert ok.status_code == 204
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401
    assert client.get("/auth/me", headers=bearer(other)).status_code == 401
    assert client.post("/auth/login", json={"email": "bye@example.com", "password": "matkhau123"}).status_code == 401
    # The same email can sign up again from scratch.
    again = signup(client, "bye@example.com")
    assert client.get("/me/state", headers=bearer(again)).json()["profile"] is None


def test_delete_leaves_no_rows(client):
    token = signup(client, "rows@example.com")
    client.put("/me/profile", json={"skin_type": "oily"}, headers=bearer(token))
    session = next(main.app.dependency_overrides[main.get_session]())
    uid = session.query(UserRow).filter_by(email="rows@example.com").one().id
    client.post("/me/delete", json={"confirm_email": "rows@example.com", "password": "matkhau123"}, headers=bearer(token))
    session.expire_all()
    for model in (UserRow, AuthSessionRow, UserStateRow, AvatarRow):
        column = model.id if model is UserRow else model.user_id
        assert session.query(model).filter(column == uid).count() == 0
