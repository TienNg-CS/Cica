from tests.conftest import register_and_verify


def signup(client, email="chat@example.com"):
    return register_and_verify(client, email=email).json()["token"]


def bearer(token: str):
    return {"Authorization": f"Bearer {token}"}


def test_ai_chats_crud_and_isolation(client):
    alice = signup(client, "alice@example.com")
    bob = signup(client, "bob@example.com")

    client.cookies.clear()  # sign-up also set the session cookie; this checks a request with neither
    assert client.get("/me/ai-chats").status_code == 401
    assert client.get("/me/ai-chats", headers=bearer(alice)).json() == []

    msgs = [
        {"id": 1, "role": "user", "text": "Dùng retinol chung với BHA được không?"},
        {"id": 2, "role": "assistant", "text": "Không nên dùng cùng một tối."},
    ]
    created = client.post("/me/ai-chats", json={"messages": msgs}, headers=bearer(alice))
    assert created.status_code == 201
    chat = created.json()
    chat_id = chat["id"]
    assert chat["title"] == "Dùng retinol chung với BHA được không?"
    assert chat["message_count"] == 2
    assert len(chat["messages"]) == 2

    # Bob cannot read, update, rename, or delete Alice's conversation.
    assert client.get("/me/ai-chats", headers=bearer(bob)).json() == []
    assert client.get(f"/me/ai-chats/{chat_id}", headers=bearer(bob)).status_code == 404
    assert client.put(f"/me/ai-chats/{chat_id}", json={"messages": msgs}, headers=bearer(bob)).status_code == 404
    assert client.patch(f"/me/ai-chats/{chat_id}", json={"title": "Hacked"}, headers=bearer(bob)).status_code == 404
    assert client.delete(f"/me/ai-chats/{chat_id}", headers=bearer(bob)).status_code == 404

    # Alice appends a message and renames the chat.
    msgs2 = [*msgs, {"id": 3, "role": "user", "text": "Vậy cách ngày được không?"}]
    updated = client.put(f"/me/ai-chats/{chat_id}", json={"messages": msgs2}, headers=bearer(alice))
    assert updated.status_code == 200
    assert updated.json()["message_count"] == 3

    renamed = client.patch(f"/me/ai-chats/{chat_id}", json={"title": "Retinol + BHA"}, headers=bearer(alice))
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Retinol + BHA"

    listed = client.get("/me/ai-chats", headers=bearer(alice)).json()
    assert len(listed) == 1 and listed[0]["title"] == "Retinol + BHA" and listed[0]["message_count"] == 3

    assert client.delete(f"/me/ai-chats/{chat_id}", headers=bearer(alice)).status_code == 204
    assert client.get("/me/ai-chats", headers=bearer(alice)).json() == []


def test_ai_chat_times_carry_a_timezone(client):
    # Without one, a browser in Vietnam (UTC+7) reads the UTC time as local and shows "7 hours ago".
    from datetime import datetime, timedelta, timezone

    token = signup(client, "tz@example.com")
    msgs = [{"id": 1, "role": "user", "text": "Hi"}]
    chat = client.post("/me/ai-chats", json={"messages": msgs}, headers=bearer(token)).json()
    listed = client.get("/me/ai-chats", headers=bearer(token)).json()[0]
    for value in (chat["created_at"], chat["updated_at"], listed["created_at"], listed["updated_at"]):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        assert parsed.tzinfo is not None, value
        assert abs(datetime.now(timezone.utc) - parsed) < timedelta(minutes=5)
