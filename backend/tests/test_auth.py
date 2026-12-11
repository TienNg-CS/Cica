from app.auth import hash_password, verify_password
from tests.conftest import register_and_verify

PROFILE = {"skin_type": "oily", "concerns": ["acne"]}


def register(client, email="an@example.com", password="matkhau123"):
    return register_and_verify(client, email=email, password=password)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_password_hashing():
    stored = hash_password("matkhau123")
    assert "matkhau123" not in stored
    assert verify_password("matkhau123", stored)
    assert not verify_password("sai-mat-khau", stored)
    assert hash_password("matkhau123") != stored  # random salt


def test_register_login_me_logout(client):
    created = register(client, email="  An@Example.com ")
    assert created.status_code == 200
    assert created.json()["user"]["email"] == "an@example.com"
    assert created.json()["user"]["email_verified"] is True

    login = client.post("/auth/login", json={"email": "an@example.com", "password": "matkhau123"})
    assert login.status_code == 200
    token = login.json()["token"]

    assert client.get("/auth/me", headers=bearer(token)).json()["email"] == "an@example.com"
    assert client.post("/auth/logout", headers=bearer(token)).status_code == 204
    assert client.get("/auth/me", headers=bearer(token)).status_code == 401


def test_register_requires_email_verification_before_login(client):
    pending = client.post("/auth/register", json={"email": "new@example.com", "password": "matkhau123"})
    assert pending.status_code == 201
    assert pending.json()["requires_verification"] is True
    assert client.post("/auth/login", json={"email": "new@example.com", "password": "matkhau123"}).status_code == 403
    assert client.post("/auth/verify-email", json={"email": "new@example.com", "code": "000000"}).status_code == 400


def test_register_rejects_duplicates_and_weak_input(client):
    assert register(client).status_code == 200
    assert client.post("/auth/register", json={"email": "an@example.com", "password": "matkhau123"}).status_code == 409
    assert client.post("/auth/register", json={"email": "khong-phai-email", "password": "matkhau123"}).status_code == 422
    assert client.post("/auth/register", json={"email": "b@example.com", "password": "ngan"}).status_code == 422


def test_login_failures_do_not_reveal_which_part_was_wrong(client):
    register(client)
    wrong_password = client.post("/auth/login", json={"email": "an@example.com", "password": "sai-mat-khau"})
    unknown_email = client.post("/auth/login", json={"email": "ai@example.com", "password": "matkhau123"})
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_protected_endpoints_need_a_valid_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/me/state").status_code == 401
    assert client.get("/auth/me", headers=bearer("token-bia")).status_code == 401


def test_state_roundtrip_is_per_user(client):
    a = register(client, email="a@example.com").json()["token"]
    b = register(client, email="b@example.com").json()["token"]

    assert client.get("/me/state", headers=bearer(a)).json() == {"profile": None, "routine": None}

    state = {"profile": PROFILE, "routine": {"am": ["cerave-foaming-cleanser"], "pm": []}}
    assert client.put("/me/state", headers=bearer(a), json=state).status_code == 200

    got = client.get("/me/state", headers=bearer(a)).json()
    assert got["profile"]["skin_type"] == "oily"
    assert got["routine"]["am"] == ["cerave-foaming-cleanser"]
    assert client.get("/me/state", headers=bearer(b)).json() == {"profile": None, "routine": None}


def test_state_rejects_invalid_profile(client):
    token = register(client).json()["token"]
    bad = client.put("/me/state", headers=bearer(token), json={"profile": {"skin_type": "alien"}})
    assert bad.status_code == 422


def test_put_profile_keeps_the_saved_routine(client):
    token = register(client).json()["token"]
    routine = {"am": ["cerave-foaming-cleanser"], "pm": ["cerave-pm-facial-moisturizing-lotion"]}
    client.put("/me/state", headers=bearer(token), json={"profile": PROFILE, "routine": routine})

    new_profile = {"skin_type": "dry", "sensitivity": "high", "concerns": ["dehydration", "redness"],
                   "experience": "beginner", "budget_vnd": 800000, "avoid_fragrance": True}
    saved = client.put("/me/profile", headers=bearer(token), json=new_profile)
    assert saved.status_code == 200
    assert saved.json()["skin_type"] == "dry"

    state = client.get("/me/state", headers=bearer(token)).json()
    assert state["profile"]["concerns"] == ["dehydration", "redness"]
    assert state["profile"]["avoid_fragrance"] is True
    assert state["routine"]["am"] == routine["am"] and state["routine"]["pm"] == routine["pm"]


def test_put_profile_creates_state_and_validates(client):
    token = register(client).json()["token"]
    assert client.put("/me/profile", headers=bearer(token), json={"skin_type": "oily"}).status_code == 200
    assert client.get("/me/state", headers=bearer(token)).json()["routine"] is None
    assert client.put("/me/profile", headers=bearer(token), json={"skin_type": "alien"}).status_code == 422
    assert client.put("/me/profile", headers=bearer(token), json={"skin_type": "oily", "budget_vnd": -5}).status_code == 422
    client.cookies.clear()  # sign-up also set the session cookie; this checks a request with neither
    assert client.put("/me/profile", json={"skin_type": "oily"}).status_code == 401


def test_cookie_session_lifecycle(client):
    res = register(client, email="cookie@example.com")
    assert res.status_code == 200
    set_cookie = res.headers.get("set-cookie", "")
    assert "skincare_session=" in set_cookie
    assert "HttpOnly" in set_cookie

    # Authenticated without an explicit Authorization header (cookie is sent automatically by TestClient)
    assert client.get("/auth/me").json()["email"] == "cookie@example.com"
    assert client.get("/me/state").status_code == 200

    out = client.post("/auth/logout")
    assert out.status_code == 204
    assert client.get("/auth/me").status_code == 401
