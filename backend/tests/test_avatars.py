from tests.conftest import register_and_verify

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200


def register(client, email="an@example.com"):
    return register_and_verify(client, email=email).json()["token"]


def put(client, token, data, ctype):
    return client.put("/me/avatar", content=data, headers={"Authorization": f"Bearer {token}", "Content-Type": ctype})


def test_upload_serve_replace_delete(client):
    token = register(client)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["avatar_url"] is None

    first = put(client, token, JPEG, "image/jpeg")
    assert first.status_code == 200
    url = first.json()["avatar_url"]
    served = client.get(url)
    assert served.status_code == 200 and served.content == JPEG
    assert served.headers["content-type"] == "image/jpeg"
    assert "immutable" in served.headers["cache-control"]

    second = put(client, token, PNG, "image/png").json()["avatar_url"]
    assert second != url
    assert client.get(url).status_code == 404  # old picture removed
    assert client.get(second).headers["content-type"] == "image/png"

    gone = client.delete("/me/avatar", headers={"Authorization": f"Bearer {token}"})
    assert gone.json()["avatar_url"] is None
    assert client.get(second).status_code == 404


def test_rejects_bad_uploads(client):
    token = register(client)
    assert put(client, token, b"<svg onload=alert(1)>", "image/svg+xml").status_code == 415
    assert put(client, token, b"not an image at all", "image/jpeg").status_code == 400
    assert put(client, token, b"\xff\xd8\xff" + b"\x00" * (301 * 1024), "image/jpeg").status_code == 413
    assert put(client, token, b"", "image/png").status_code == 400
    client.cookies.clear()  # sign-up also set the session cookie; this checks a request with neither
    assert client.put("/me/avatar", content=JPEG, headers={"Content-Type": "image/jpeg"}).status_code == 401


def test_avatar_is_per_user(client):
    a = register(client, "a@example.com")
    b = register(client, "b@example.com")
    put(client, a, JPEG, "image/jpeg")
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {b}"}).json()["avatar_url"] is None
    assert client.get("/avatars/xyz").status_code == 404
