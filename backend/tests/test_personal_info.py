from .conftest import register_and_verify


def _auth(client):
    # Sign-up needs the emailed 6-digit code since the OTP change.
    r = register_and_verify(client, "info@example.com", "Test-password-1")
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_personal_info_is_saved(client):
    headers = _auth(client)
    assert client.get("/me/info", headers=headers).json() == {"name": "", "birthday": None, "gender": "", "city": ""}
    info = {"name": "Ngọc Anh", "birthday": "2005-03-14", "gender": "female", "city": "TP. Hồ Chí Minh"}
    assert client.put("/me/info", json=info, headers=headers).status_code == 200
    assert client.get("/me/info", headers=headers).json() == info


def test_personal_info_and_preferences_do_not_overwrite_each_other(client):
    headers = _auth(client)
    info = {"name": "Ngọc Anh", "birthday": None, "gender": "", "city": ""}
    client.put("/me/info", json=info, headers=headers)
    prefs = client.get("/me/preferences", headers=headers).json()
    client.put("/me/preferences", json={**prefs, "theme": "dark"}, headers=headers)
    assert client.get("/me/info", headers=headers).json() == info
    client.put("/me/info", json={**info, "city": "Hà Nội"}, headers=headers)
    assert client.get("/me/preferences", headers=headers).json()["theme"] == "dark"


def test_personal_info_needs_sign_in_and_valid_values(client):
    assert client.get("/me/info").status_code == 401
    assert client.put("/me/info", json={"name": "x" * 81}, headers=_auth(client)).status_code == 422
