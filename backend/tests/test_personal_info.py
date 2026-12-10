def _auth(client):
    r = client.post("/auth/register", json={"email": "info@example.com", "password": "test-password-1"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_personal_info_is_saved(client):
    headers = _auth(client)
    assert client.get("/me/info", headers=headers).json() == {"name": "", "birthday": None, "gender": "", "city": ""}
    info = {"name": "Ngọc Anh", "birthday": "2005-03-14", "gender": "female", "city": "TP. Hồ Chí Minh"}
    assert client.put("/me/info", json=info, headers=headers).status_code == 200
    assert client.get("/me/info", headers=headers).json() == info


def test_personal_info_needs_sign_in_and_valid_values(client):
    assert client.get("/me/info").status_code == 401
    assert client.put("/me/info", json={"name": "x" * 81}, headers=_auth(client)).status_code == 422
